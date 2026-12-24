import io
import hashlib
import json
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from openai import APIConnectionError
from prompt_toolkit.application.current import create_app_session
from prompt_toolkit.data_structures import Size
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from prompt_toolkit.output.vt100 import Vt100_Output

import interactive_selector
from api_pool import (
    MODEL_ORIGINS_ENV,
    POOL_ENV,
    model_origin_class_for_provider,
    resolve_pool_route,
)
from api_protocols import DEFAULT_GENERATION_PROTOCOL
from pipeline import (
    Config,
    ContentBlockedError,
    UnifiedAgent,
    get_primary_provider_route,
    validate_final_review_provider_configuration,
    validate_provider_configuration,
)
from scripts.configure_api_pool import (
    _PROFILE_CLEARED,
    ROLES,
    _collect_model_origin,
    _unknown_model_origin,
    _display_protocol_endpoints,
    _print_gemini_probe_result,
    _configure_decision,
    _configure_embedding,
    _manage_saved_decision,
    _manage_saved_embedding,
    _add_saved_api,
    _select_api,
    _edit_saved_api,
    _manage_saved_profile,
    _remove_saved_api,
    _reassign_saved_api_roles,
    _complex_proofread_api_candidates,
    _complex_proofread_route_candidates,
    _rotate_saved_api_key,
    _minimum_grants,
    activate,
    configure,
    main as configure_api_pool_main,
)
from api_pool_store import (
    CURRENT_PROFILE_VERSION,
    clear_profile,
    clear_profile_api,
    get_profile_http_consent_targets,
    get_profile_version,
    load_decision_binding,
    load_embedding_binding,
    load_profile,
    migrate_v1_profile,
    replace_profile,
    required_categories_for_role,
    save_profile,
    upgrade_profile_model_origins,
    upgrade_profile_protocol,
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
    def setUp(self):
        self._default_protocol_selector = patch(
            "scripts.configure_api_pool._select_generation_protocol",
            return_value=DEFAULT_GENERATION_PROTOCOL,
        )
        self._default_protocol_selector.start()
        self.addCleanup(self._default_protocol_selector.stop)

    def test_profile_version_rejects_non_integer_json_number(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile, _, _, _, _ = _write_v1_profile(path, {})
            profile["version"] = 1.0
            path.write_text(json.dumps(profile, ensure_ascii=False), encoding="utf-8")

            with patch(
                "api_pool_store.read_secret",
                side_effect=AssertionError("credentials must not be read"),
            ):
                with self.assertRaisesRegex(
                    ValueError,
                    "API 池版本或配置结构无效",
                ):
                    get_profile_version(path=path)

    def test_help_documents_line_mode_for_capability_management(self):
        output = io.StringIO()
        with patch("sys.stdout", new=output):
            result = configure_api_pool_main(["--help"])

        self.assertEqual(result, 0)
        self.assertIn(
            "--manage-capabilities [--line-mode]",
            output.getvalue(),
        )
        self.assertIn(
            "可追加 --line-mode 强制编号交互",
            output.getvalue(),
        )

    def test_google_protocol_setup_displays_versioned_endpoints_and_warning(self):
        output = io.StringIO()
        with patch("sys.stdout", new=output):
            _display_protocol_endpoints(
                "https://generativelanguage.googleapis.com",
                "google-interactions",
            )

        text = output.getvalue()
        self.assertIn(
            "https://generativelanguage.googleapis.com/v1/interactions",
            text,
        )
        self.assertIn(
            "https://generativelanguage.googleapis.com/v1beta/models",
            text,
        )
        self.assertIn("不会自动切换或重试", text)

    def test_google_beta_base_url_displays_beta_routes_without_stable_warning(self):
        output = io.StringIO()
        with patch("sys.stdout", new=output):
            _display_protocol_endpoints(
                "https://generativelanguage.googleapis.com/v1beta",
                "google-interactions",
            )

        text = output.getvalue()
        self.assertIn(
            "https://generativelanguage.googleapis.com/v1beta/interactions",
            text,
        )
        self.assertIn(
            "https://generativelanguage.googleapis.com/v1beta/models",
            text,
        )
        self.assertNotIn("当前生成使用稳定 v1", text)

    def test_decision_setup_discloses_unvalidated_production_reranking(self):
        output = io.StringIO()
        with patch("scripts.configure_api_pool._ask", return_value="yes"), patch(
            "scripts.configure_api_pool._confirm_google_data_tier",
            return_value="paid",
        ), patch(
            "scripts.configure_api_pool._collect_model_origin",
            return_value={
                "model_origin_class": "overseas",
                "model_producer": "Synthetic Google",
                "model_origin_evidence": "synthetic fixture",
                "model_origin_verified_at": "2026-11-26",
            },
        ), patch(
            "scripts.configure_api_pool.getpass.getpass",
            return_value="synthetic-decision-key",
        ), patch("sys.stdout", new=output):
            decision = _configure_decision()

        self.assertEqual(decision["model"], "gemini-decision-1")
        self.assertEqual(decision["grants"], ["source_text", "translation_text"])
        text = output.getvalue()
        self.assertIn("正式 RAG 会在已审核 TM", text)
        self.assertIn("门槛 0.8/0.15", text)
        self.assertIn("未经本项目人工 gold set 校准", text)
        self.assertIn("保持 D1 未绑定或在管理菜单中停用", text)
        self.assertIn("Choice/Score 仅用于受控评测", text)

    def _saved_api_assignment_settings(self):
        roles = tuple(
            role for role, _, _ in ROLES
            if role not in {
                "REWORK_MODEL",
                "KNOWLEDGE_REVIEW_MODEL",
                "METADATA_TRANSLATION_MODEL",
            }
        )
        pool = {
            slot: {
                "base_url": f"https://{slot}.test/v1",
                "model": f"model-{slot}",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
            for slot in ("main", "secondary")
        }
        assignments = {role: "main" for role in roles}
        grants = {
            "pool-main": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ]
        }
        keys = {"main": "synthetic-main-key", "secondary": "synthetic-secondary-key"}
        return pool, assignments, "", grants, keys, None

    def test_saved_api_roles_can_be_reassigned_without_adding_an_api(self):
        settings = self._saved_api_assignment_settings()
        selections = iter(
            (
                "main",
                "main",
                "main",
                "secondary",
                "secondary",
                "main",
                "secondary",
                "main",
                "main",
                "",
                "",
                "",
            )
        )
        updated = object()
        with patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda *args, **kwargs: next(selections),
        ), patch(
            "scripts.configure_api_pool._save_managed_profile",
            return_value=updated,
        ) as save_profile, patch(
            "builtins.input",
            side_effect=("yes", "yes"),
        ):
            result = _reassign_saved_api_roles(Path("synthetic-profile.json"), settings)

        self.assertIs(result, updated)
        saved = save_profile.call_args.args
        self.assertEqual(saved[1], settings[0])
        self.assertEqual(saved[2]["ANNOTATION_MODEL"], "main")
        self.assertEqual(saved[2]["INITIAL_MODEL"], "secondary")
        self.assertEqual(saved[2]["PROOFREAD_MODEL"], "main")
        self.assertEqual(saved[2]["REWORK_MODEL"], "secondary")
        self.assertEqual(saved[2]["KNOWLEDGE_REVIEW_MODEL"], "main")
        self.assertEqual(
            saved[2]["METADATA_TRANSLATION_MODEL"],
            "secondary",
        )
        self.assertEqual(
            saved[4],
            {
                "pool-main": [
                    "book_knowledge",
                    "source_text",
                    "translation_text",
                ],
                "pool-secondary": [
                    "book_knowledge",
                    "source_text",
                    "translation_text",
                ],
            },
        )
        self.assertEqual(saved[5], settings[4])

    def test_saved_api_role_reassignment_cancel_preserves_profile(self):
        settings = self._saved_api_assignment_settings()
        selections = iter(("secondary", "main", None))
        with patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda *args, **kwargs: next(selections),
        ), patch(
            "scripts.configure_api_pool._save_managed_profile"
        ) as save_profile:
            result = _reassign_saved_api_roles(Path("synthetic-profile.json"), settings)

        self.assertIs(result, settings)
        save_profile.assert_not_called()

    def test_knowledge_review_role_has_minimal_grants_and_requires_v11(self):
        self.assertEqual(
            _minimum_grants(
                {"KNOWLEDGE_REVIEW_MODEL": "review"},
                "",
                version=6,
            ),
            {"pool-review": ["book_knowledge", "source_text"]},
        )

    def test_metadata_translation_role_has_source_text_only_grant_and_requires_v12(self):
        self.assertEqual(
            _minimum_grants(
                {"METADATA_TRANSLATION_MODEL": "metadata"},
                "",
                version=6,
            ),
            {"pool-metadata": ["source_text"]},
        )

    def test_complex_proofread_role_requires_v13_and_full_translation_grants(self):
        self.assertEqual(
            _minimum_grants(
                {"COMPLEX_PROOFREAD_MODEL": "complex"},
                "",
                version=6,
            ),
            {
                "pool-complex": [
                    "book_knowledge",
                    "source_text",
                    "translation_text",
                ]
            },
        )

    def test_complex_proofread_candidates_require_explicit_overseas_source(self):
        pool = {
            slot: {
                "base_url": f"https://{slot}.test/v1",
                "model": f"model-{slot}",
                "model_origin_class": origin,
            }
            for slot, origin in (
                ("proofread", "overseas"),
                ("review", "overseas"),
                ("complex", "overseas"),
                ("shared-endpoint", "overseas"),
                ("shared-model", "overseas"),
                ("unknown", "unknown"),
                ("domestic", "domestic"),
            )
        }
        pool["shared-endpoint"]["base_url"] = pool["proofread"]["base_url"]
        pool["shared-model"]["model"] = pool["proofread"]["model"]
        candidates = _complex_proofread_api_candidates(
            pool,
            {
                "PROOFREAD_MODEL": "proofread",
                "FINAL_REVIEW_MODEL": "review",
            },
        )

        self.assertEqual(set(candidates), {"complex"})

    def test_complex_proofread_route_candidates_require_independent_routes(self):
        pool = {
            slot: {
                "base_url": f"https://{slot}.test/v1",
                "model": f"model-{slot}",
            }
            for slot in (
                "proofread",
                "review",
                "complex",
                "shared-endpoint",
                "shared-model",
            )
        }
        pool["shared-endpoint"]["base_url"] = pool["proofread"]["base_url"]
        pool["shared-model"]["model"] = pool["proofread"]["model"]

        candidates = _complex_proofread_route_candidates(
            pool,
            {
                "PROOFREAD_MODEL": "proofread",
                "FINAL_REVIEW_MODEL": "review",
            },
        )

        self.assertEqual(set(candidates), {"complex"})

    def test_saved_roles_can_bind_explicit_overseas_complex_proofreader(self):
        settings = self._saved_api_assignment_settings()
        settings[0]["secondary"].update(
            {
                "model_origin_class": "overseas",
                "model_producer": "Synthetic overseas provider",
                "model_origin_evidence": "synthetic test fixture",
                "model_origin_verified_at": "2026-11-27",
            }
        )

        selections = iter(
            (
                *("main" for _ in ROLES),
                "",
                "secondary",
                "",
            )
        )
        updated = object()
        with (
            patch(
                "scripts.configure_api_pool._select_api",
                side_effect=lambda *args, **kwargs: next(selections),
            ),
            patch(
                "scripts.configure_api_pool._save_managed_profile",
                return_value=updated,
            ) as save_profile,
            patch("builtins.input", side_effect=("yes", "yes")),
        ):
            result = _reassign_saved_api_roles(
                Path("synthetic-profile.json"),
                settings,
            )

        self.assertIs(result, updated)
        saved = save_profile.call_args.args
        self.assertEqual(
            saved[2]["COMPLEX_PROOFREAD_MODEL"],
            "secondary",
        )
        self.assertEqual(
            saved[4]["pool-secondary"],
            ["book_knowledge", "source_text", "translation_text"],
        )

    def test_annotation_and_initial_context_require_translation_text_in_v14(self):
        old_categories = {"source_text", "book_knowledge"}
        full_categories = {
            "source_text",
            "translation_text",
            "book_knowledge",
        }
        for role in ("ANNOTATION_MODEL", "INITIAL_MODEL"):
            with self.subTest(role=role):
                self.assertEqual(
                    required_categories_for_role(role, version=13),
                    old_categories,
                )
                self.assertEqual(
                    required_categories_for_role(
                        role,
                        version=CURRENT_PROFILE_VERSION,
                    ),
                    full_categories,
                )
        self.assertEqual(
            _minimum_grants(
                {
                    "ANNOTATION_MODEL": "main",
                    "INITIAL_MODEL": "main",
                },
                "",
                version=13,
            ),
            {
                "pool-main": [
                    "book_knowledge",
                    "source_text",
                    "translation_text",
                ]
            },
        )

    def test_v13_profile_without_translation_text_grant_is_not_silently_upgraded(self):
        pool, assignments, fallback, _, keys, embedding = (
            self._saved_api_assignment_settings()
        )
        pool["complex"] = {
            **pool["secondary"],
            "base_url": "https://complex.test/v1",
            "model": "model-complex",
        }
        keys["complex"] = "synthetic-complex-key"
        assignments = {
            **assignments,
            "REWORK_MODEL": "secondary",
            "KNOWLEDGE_REVIEW_MODEL": "main",
            "METADATA_TRANSLATION_MODEL": "main",
            "PROOFREAD_MODEL": "secondary",
            "REFLECTION_MODEL": "secondary",
            "STYLE_MODEL": "secondary",
            "COMPLEX_PROOFREAD_MODEL": "complex",
        }
        for slot in ("secondary", "complex"):
            pool[slot].update(
                {
                    "model_origin_class": "overseas",
                    "model_producer": "Synthetic provider",
                    "model_origin_evidence": "synthetic fixture",
                    "model_origin_verified_at": "2026-11-27",
                }
            )
        legacy_grants = {
            "pool-main": ["book_knowledge", "source_text"],
            "pool-secondary": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ],
            "pool-complex": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ],
        }

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with patch("api_pool_store.write_secret"):
                save_profile(
                    pool,
                    assignments,
                    fallback,
                    legacy_grants,
                    keys,
                    validate_provider_base_url,
                    embedding=embedding,
                    path=path,
                    profile_version=13,
                )

            profile = json.loads(path.read_text(encoding="utf-8"))

        self.assertEqual(profile["version"], 13)
        self.assertEqual(profile["grants"], legacy_grants)

    def test_saved_api_role_reassignment_grant_decline_preserves_profile(self):
        settings = self._saved_api_assignment_settings()
        selections = iter(
            (
                "main",
                "main",
                "main",
                "main",
                "secondary",
                "secondary",
                "main",
                "main",
                "main",
                "",
                "",
                "",
            )
        )
        with patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda *args, **kwargs: next(selections),
        ), patch(
            "scripts.configure_api_pool._save_managed_profile"
        ) as save_profile, patch(
            "builtins.input",
            return_value="no",
        ):
            result = _reassign_saved_api_roles(Path("synthetic-profile.json"), settings)

        self.assertIs(result, settings)
        save_profile.assert_not_called()

    def test_saved_api_role_reassignment_final_decline_preserves_profile(self):
        settings = self._saved_api_assignment_settings()
        selections = iter(
            (
                "main",
                "main",
                "main",
                "main",
                "secondary",
                "secondary",
                "main",
                "main",
                "main",
                "",
                "",
                "",
            )
        )
        with patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda *args, **kwargs: next(selections),
        ), patch(
            "scripts.configure_api_pool._save_managed_profile"
        ) as save_profile, patch(
            "builtins.input",
            side_effect=("yes", "no"),
        ):
            result = _reassign_saved_api_roles(Path("synthetic-profile.json"), settings)

        self.assertIs(result, settings)
        save_profile.assert_not_called()

    def test_saved_api_role_reassignment_rejects_shared_reviewer_route(self):
        settings = self._saved_api_assignment_settings()
        selections = iter(
            (
                "main", "main", "main", "main", "main",
                "main", "main", "main", "main", "main", "",
            )
        )
        with patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda *args, **kwargs: next(selections),
        ), patch(
            "scripts.configure_api_pool._save_managed_profile"
        ) as save_profile:
            with self.assertRaisesRegex(ValueError, "终审模型必须"):
                _reassign_saved_api_roles(Path("synthetic-profile.json"), settings)

        save_profile.assert_not_called()

    def test_saved_api_role_reassignment_rejects_fallback_shared_with_role(self):
        settings = self._saved_api_assignment_settings()
        selections = iter(
            (
                "main", "main", "main", "main", "main",
                "main", "main", "main", "main", "", "", "main",
            )
        )
        with patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda *args, **kwargs: next(selections),
        ), patch(
            "scripts.configure_api_pool._save_managed_profile"
        ) as save_profile:
            with self.assertRaisesRegex(ValueError, "备用 API 必须不同"):
                _reassign_saved_api_roles(Path("synthetic-profile.json"), settings)

        save_profile.assert_not_called()

    def test_saved_api_management_menu_exposes_role_reassignment(self):
        settings = self._saved_api_assignment_settings()
        updated = object()
        with patch(
            "scripts.configure_api_pool.select_option",
            side_effect=("assignments", "use"),
        ), patch(
            "scripts.configure_api_pool._reassign_saved_api_roles",
            return_value=updated,
        ) as reassign:
            result = _manage_saved_profile(Path("synthetic-profile.json"), settings)

        self.assertIs(result, updated)
        reassign.assert_called_once_with(
            Path("synthetic-profile.json"),
            settings,
        )

    def test_saved_api_management_requires_exact_clear_confirmation(self):
        settings = self._saved_api_assignment_settings()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            path.write_text("synthetic profile", encoding="utf-8")
            with patch(
                "scripts.configure_api_pool.select_option",
                side_effect=("clear", "use"),
            ), patch(
                "scripts.configure_api_pool._ask",
                return_value="clear",
            ), patch(
                "scripts.configure_api_pool.clear_profile"
            ) as clear:
                result = _manage_saved_profile(path, settings)

        self.assertIs(result, settings)
        clear.assert_not_called()

    def test_saved_api_management_clear_exits_after_removing_profile(self):
        settings = self._saved_api_assignment_settings()
        path = Path("synthetic-profile.json")
        with patch(
            "scripts.configure_api_pool.select_option",
            return_value="clear",
        ), patch(
            "scripts.configure_api_pool._ask",
            return_value="CLEAR",
        ), patch(
            "scripts.configure_api_pool.clear_profile",
            return_value=True,
        ) as clear:
            result = _manage_saved_profile(path, settings)

        self.assertIs(result, _PROFILE_CLEARED)
        clear.assert_called_once_with(path=path)

    def test_interactive_line_mode_reassigns_saved_profile_with_synthetic_credentials(
        self,
    ):
        settings = self._saved_api_assignment_settings()
        answers = iter(
            (
                "yes",
                "yes",
                "3",
                "1",
                "1",
                "1",
                "1",
                "2",
                "1",
                "1",
                "1",
                "1",
                "",
                "",
                "",
                "yes",
                "yes",
                "1",
                "no",
            )
        )
        vault = {}
        output = io.StringIO()

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with (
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
            ):
                save_profile(
                    *settings[:5],
                    validate_provider_base_url,
                    embedding=settings[5],
                    path=path,
                    profile_version=6,
                )
                with (
                    patch(
                        "scripts.configure_api_pool._persistent_profile_path",
                        return_value=path,
                    ),
                    patch(
                        "builtins.input",
                        side_effect=lambda _: next(answers),
                    ),
                    patch("sys.stdout", new=output),
                ):
                    result = configure_api_pool_main(
                        ["--interactive", "--line-mode"]
                    )

                updated = load_profile(
                    validate_provider_base_url,
                    path=path,
                )

        self.assertEqual(result, 0)
        self.assertEqual(updated[1]["INITIAL_MODEL"], "secondary")
        self.assertEqual(
            updated[3]["pool-secondary"],
            ["book_knowledge", "source_text", "translation_text"],
        )
        self.assertEqual(set(updated[4]), {"main", "secondary"})
        self.assertEqual(len(vault), 2)
        self.assertNotIn("synthetic-main-key", output.getvalue())
        self.assertNotIn("synthetic-secondary-key", output.getvalue())
        self.assertIn("职责与回退配置已更新", output.getvalue())

    def test_keyboard_tui_reassigns_saved_profile_with_synthetic_credentials(
        self,
    ):
        settings = self._saved_api_assignment_settings()
        selector_keys = iter(
            (
                b"\x1b[B\x1b[B\r",
                b"\r",
                b"\r",
                b"\r",
                b"\r",
                b"\x1b[B\r",
                b"\r",
                b"\r",
                b"\r",
                b"\r",
                b"\r",
                b"\r",
                b"\r",
                b"\r",
            )
        )
        answers = iter(("yes", "yes", "yes", "yes", "no"))
        vault = {}
        output = io.StringIO()

        def keyboard_select(title, options, *, default=None):
            with create_pipe_input() as pipe:
                pipe.send_bytes(next(selector_keys))
                return interactive_selector.select_option(
                    title,
                    options,
                    default=default,
                    ui_input=pipe,
                    ui_output=DummyOutput(),
                )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with (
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
            ):
                save_profile(
                    *settings[:5],
                    validate_provider_base_url,
                    embedding=settings[5],
                    path=path,
                    profile_version=6,
                )
                with (
                    patch(
                        "scripts.configure_api_pool._persistent_profile_path",
                        return_value=path,
                    ),
                    patch(
                        "scripts.configure_api_pool.select_option",
                        side_effect=keyboard_select,
                    ),
                    patch(
                        "interactive_selector.supports_keyboard_selector",
                        return_value=True,
                    ),
                    patch(
                        "builtins.input",
                        side_effect=lambda _: next(answers),
                    ),
                    patch("sys.stdout", new=output),
                ):
                    result = configure_api_pool_main(["--interactive"])

                updated = load_profile(
                    validate_provider_base_url,
                    path=path,
                )

        self.assertEqual(result, 0)
        self.assertEqual(
            updated[1]["INITIAL_MODEL"],
            "secondary",
            output.getvalue(),
        )
        self.assertEqual(
            updated[3]["pool-secondary"],
            ["book_knowledge", "source_text", "translation_text"],
        )
        self.assertEqual(set(updated[4]), {"main", "secondary"})
        self.assertEqual(len(vault), 2)
        self.assertNotIn("synthetic-main-key", output.getvalue())
        self.assertNotIn("synthetic-secondary-key", output.getvalue())
        self.assertIn("职责与回退配置已更新", output.getvalue())

    def test_api_selector_scrolls_in_compact_terminal_without_leaking_url(self):
        rendered = io.StringIO()
        output = Vt100_Output(
            rendered,
            get_size=lambda: Size(rows=16, columns=42),
            term="xterm",
        )
        pool = {
            f"api-{index:02d}": {
                "base_url": (
                    f"https://user:private-{index}@api-{index}.example/"
                    f"private/path?token=private-{index}"
                ),
                "model": f"model-{index}",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
            }
            for index in range(15)
        }

        with create_pipe_input() as input_stream:
            input_stream.send_text("\x1b[6~" + "\x1b[B" * 6 + "\r")
            with create_app_session(input=input_stream, output=output):
                with patch(
                    "interactive_selector.supports_keyboard_selector",
                    return_value=True,
                ):
                    selected = _select_api("Choose API", pool)

        self.assertEqual(selected, "api-14")
        self.assertNotIn("private-", rendered.getvalue())
        self.assertNotIn("/private/path", rendered.getvalue())
        self.assertNotIn("token=", rendered.getvalue())

    def test_api_wizard_requires_http_consent_before_reading_key(self):
        answers = [
            "main",
            "http://provider.test/v1",
            "yes",
            "model-a",
            "",
            "yes",
            "no",
        ]
        input_prompts = []

        def answer(prompt):
            input_prompts.append(prompt)
            return answers.pop(0)

        def read_key(prompt):
            self.assertTrue(
                any("确认授权这些类别" in item for item in input_prompts)
            )
            return "synthetic-key"

        with patch(
            "builtins.input",
            side_effect=answer,
        ), patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda prompt, _pool, **kwargs: (
                "" if kwargs.get("empty_label") else "main"
            ),
        ), patch(
            "getpass.getpass",
            side_effect=read_key,
        ) as get_key:
            settings = configure()

        self.assertTrue(settings[0]["main"]["allow_insecure_http"])
        self.assertEqual(settings[0]["main"]["model_origin_class"], "unknown")
        self.assertEqual(
            settings[0]["main"]["protocol"],
            "openai-compatible-chat",
        )
        self.assertTrue(any("添加 API 标识" in prompt for prompt in input_prompts))
        self.assertTrue(any("API Base URL" in prompt for prompt in input_prompts))
        self.assertTrue(any("渠道模型 ID" in prompt for prompt in input_prompts))
        self.assertFalse(
            any("模型生产方来源" in prompt for prompt in input_prompts)
        )
        self.assertFalse(any("生成协议" in prompt for prompt in input_prompts))
        get_key.assert_called_once_with("API main 的 Key（不显示）：")

    def test_api_wizard_defaults_model_origin_to_unknown_without_prompt(self):
        answers = [
            "main",
            "https://provider.test/v1",
            "model-a",
            "",
            "yes",
            "no",
        ]

        prompts = []

        def answer(prompt):
            prompts.append(prompt)
            return answers.pop(0)

        with patch("builtins.input", side_effect=answer), patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda prompt, _pool, **kwargs: (
                "" if kwargs.get("empty_label") else "main"
            ),
        ), patch(
            "getpass.getpass",
            return_value="synthetic-key",
        ):
            settings = configure()

        self.assertEqual(
            settings[0]["main"],
            {
                "base_url": "https://provider.test/v1",
                "model": "model-a",
                "protocol": "openai-compatible-chat",
                **_unknown_model_origin(),
            },
        )
        self.assertFalse(any("模型生产方来源" in prompt for prompt in prompts))

    def test_api_wizard_declined_data_grant_does_not_read_key(self):
        answers = [
            "main",
            "https://provider.test/v1",
            "model-a",
            "",
            "no",
        ]
        with patch(
            "builtins.input",
            side_effect=answers,
        ), patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda prompt, _pool, **kwargs: (
                "" if kwargs.get("empty_label") else "main"
            ),
        ), patch("getpass.getpass") as get_key:
            with self.assertRaisesRegex(PermissionError, "未获明确授权"):
                configure()

        get_key.assert_not_called()

    def test_api_wizard_rejects_overlong_model_before_role_and_key_collection(self):
        slot_prompts = iter(("main", ""))

        def answer(prompt):
            if "添加 API 标识" in prompt:
                return next(slot_prompts)
            if "API Base URL" in prompt:
                return "https://provider.test/v1"
            if "渠道模型 ID" in prompt:
                return "m" * 257
            self.fail(f"Unexpected prompt after invalid model ID: {prompt}")

        with patch("builtins.input", side_effect=answer), patch(
            "getpass.getpass"
        ) as get_key:
            with self.assertRaisesRegex(ValueError, "至少需要一个 API"):
                configure()

        get_key.assert_not_called()

    def test_api_wizard_rejects_control_character_model_before_role_and_key_collection(self):
        slot_prompts = iter(("main", ""))

        def answer(prompt):
            if "添加 API 标识" in prompt:
                return next(slot_prompts)
            if "API Base URL" in prompt:
                return "https://provider.test/v1"
            if "渠道模型 ID" in prompt:
                return "model-\x1b"
            self.fail(f"Unexpected prompt after invalid model ID: {prompt}")

        with patch("builtins.input", side_effect=answer), patch(
            "getpass.getpass"
        ) as get_key:
            with self.assertRaisesRegex(ValueError, "至少需要一个 API"):
                configure()

        get_key.assert_not_called()

    def test_saved_api_add_and_edit_reject_overlong_model_before_saving(self):
        roles = (
            "ANNOTATION_MODEL",
            "KNOWLEDGE_MODEL",
            "INITIAL_MODEL",
            "PROOFREAD_MODEL",
            "REFLECTION_MODEL",
            "STYLE_MODEL",
        )
        settings = (
            {
                "main": {
                    "base_url": "https://main.test/v1",
                    "model": "current-model",
                    "protocol": "openai-compatible-chat",
                }
            },
            {role: "main" for role in roles},
            "",
            {
                "pool-main": [
                    "book_knowledge",
                    "source_text",
                    "translation_text",
                ]
            },
            {"main": "synthetic-key"},
            None,
        )
        path = Path("synthetic-profile.json")
        long_model_id = "m" * 257
        with patch(
            "scripts.configure_api_pool.get_profile_version",
            return_value=6,
        ), patch(
            "builtins.input",
            side_effect=("new-api", "https://new.test/v1", long_model_id),
        ), patch("scripts.configure_api_pool._select_api") as select_api, patch(
            "scripts.configure_api_pool._save_managed_profile"
        ) as save_profile, patch("getpass.getpass") as get_key:
            with self.assertRaisesRegex(ValueError, "API 模型 ID 无效"):
                _add_saved_api(path, settings)

            select_api.assert_not_called()
            save_profile.assert_not_called()
            get_key.assert_not_called()

        with patch(
            "scripts.configure_api_pool._select_api",
            return_value="main",
        ), patch(
            "builtins.input",
            side_effect=("https://main.test/v1", long_model_id),
        ), patch(
            "scripts.configure_api_pool._save_managed_profile"
        ) as save_profile:
            with self.assertRaisesRegex(ValueError, "API 模型 ID 无效"):
                _edit_saved_api(path, settings)

            save_profile.assert_not_called()

    def test_api_wizard_http_decline_does_not_read_key(self):
        with patch(
            "builtins.input",
            side_effect=["main", "http://provider.test/v1", "no"],
        ), patch("getpass.getpass") as get_key:
            with self.assertRaisesRegex(PermissionError, "未授权公网 HTTP"):
                configure()
        get_key.assert_not_called()

    def test_new_wizard_saves_isolated_profile_before_activation(self):
        answers = [
            "main",
            "https://main.test/v1",
            "model-main",
            "",
            "yes",
            "no",
            "yes",
        ]
        vault = {}

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with patch(
                "scripts.configure_api_pool._persistent_profile_path",
                return_value=path,
            ), patch(
                "builtins.input",
                side_effect=answers,
            ), patch(
                "scripts.configure_api_pool._select_api",
                side_effect=lambda prompt, _pool, **kwargs: (
                    "" if kwargs.get("empty_label") else "main"
                ),
            ), patch(
                "getpass.getpass",
                return_value="synthetic-only-key",
            ), patch(
                "api_pool_store.write_secret",
                side_effect=lambda ref, value: vault.update({ref: value}),
            ), patch(
                "api_pool_store.delete_secret",
                side_effect=lambda ref: vault.pop(ref, None),
            ), patch.dict(os.environ, {}, clear=True):
                result = configure_api_pool_main([])

                self.assertEqual(result, 0)
                self.assertEqual(
                    os.environ["TRANSLATORAI_POOL_KEY_MAIN"],
                    "synthetic-only-key",
                )
                self.assertNotIn("synthetic-only-key", os.environ[POOL_ENV])

            serialized = path.read_text(encoding="utf-8")
            profile = json.loads(serialized)
            self.assertEqual(profile["version"], CURRENT_PROFILE_VERSION)
            self.assertEqual(
                profile["pool"]["main"]["protocol"],
                "openai-compatible-chat",
            )
            self.assertNotIn("synthetic-only-key", serialized)
            credential_ref = profile["pool"]["main"]["credential_ref"]
            self.assertEqual(
                json.loads(vault[credential_ref])["key"],
                "synthetic-only-key",
            )

    def test_interactive_wizard_continues_in_temporary_profile_session(self):
        import translator_cli

        settings = ({}, {}, "", {}, {}, None)
        answers = iter(("no", "yes"))
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ,
            {},
            clear=True,
        ), patch(
            "scripts.configure_api_pool._persistent_profile_path",
            return_value=Path(directory) / "api-pool.json",
        ), patch(
            "scripts.configure_api_pool.configure",
            return_value=settings,
        ), patch(
            "scripts.configure_api_pool._new_api_probe_menu",
            return_value=settings,
        ), patch(
            "scripts.configure_api_pool.activate",
        ) as activate_pool, patch(
            "builtins.input",
            side_effect=lambda _: next(answers),
        ), patch(
            "translator_cli.run_session",
            return_value=0,
        ) as run_session:
            result = configure_api_pool_main(
                ["--interactive", "--line-mode"]
            )
            self.assertEqual(
                os.environ["TRANSLATORAI_TEMP_API_SESSION"],
                "1",
            )

        self.assertEqual(result, 0)
        activate_pool.assert_called_once_with(*settings)
        run_session.assert_called_once_with(line_mode=True)

    def test_interactive_saved_profile_defers_key_activation(self):
        import translator_cli

        answers = iter(("yes", "no", "yes"))
        output = io.StringIO()

        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ,
            {},
            clear=True,
        ), patch(
            "scripts.configure_api_pool._persistent_profile_path",
            return_value=Path(directory) / "api-pool.json",
        ), patch(
            "scripts.configure_api_pool.retry_pending_credential_cleanup",
            return_value=False,
        ), patch(
            "scripts.configure_api_pool.load_profile",
        ) as load_saved_profile, patch(
            "scripts.configure_api_pool.get_profile_version",
        ) as get_profile_version, patch(
            "scripts.configure_api_pool.get_profile_http_consent_targets",
        ) as get_http_targets, patch(
            "scripts.configure_api_pool.activate",
        ) as activate_pool, patch(
            "builtins.input",
            side_effect=lambda _: next(answers),
        ), patch(
            "sys.stdout",
            new=output,
        ), patch(
            "translator_cli.run_session",
            return_value=0,
        ) as run_session:
            profile_path = Path(directory) / "api-pool.json"
            profile_path.write_text("{}", encoding="utf-8")
            result = configure_api_pool_main(
                ["--interactive", "--line-mode"]
            )

            self.assertEqual(result, 0)
            self.assertNotIn(POOL_ENV, os.environ)
            self.assertNotIn(
                "TRANSLATORAI_POOL_KEY_MAIN",
                os.environ,
            )

        activate_pool.assert_not_called()
        load_saved_profile.assert_not_called()
        get_profile_version.assert_not_called()
        get_http_targets.assert_not_called()
        run_session.assert_called_once_with(line_mode=True)
        self.assertIn(
            "进入工作流菜单前不会读取其凭据",
            output.getvalue(),
        )

    def test_temporary_api_session_passes_activated_config_to_provider_child(self):
        import translator_cli

        pool = {
            "main": {
                "base_url": "https://api.example/v1",
                "model": "synthetic-model",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
        }
        assignments = {role: "main" for role, _, _ in ROLES}
        settings = (
            pool,
            assignments,
            "",
            {
                "pool-main": [
                    "source_text",
                    "translation_text",
                    "book_knowledge",
                ]
            },
            {"main": "synthetic-only-key"},
            None,
        )
        answers = iter(("no", "yes"))
        provider_runner = MagicMock(return_value=MagicMock(returncode=0))
        output = io.StringIO()

        def enter_workflow_session(*, line_mode=False):
            self.assertTrue(line_mode)
            runner = translator_cli._process_runner_with_saved_profile(
                provider_runner,
                input_fn=lambda _: "no",
                output=output,
            )
            runner(
                ["synthetic-provider-action"],
                check=False,
                shell=False,
                stdin=None,
                stdout=None,
                stderr=None,
            )
            return 0

        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ,
            {},
            clear=True,
        ), patch(
            "scripts.configure_api_pool._persistent_profile_path",
            return_value=Path(directory) / "api-pool.json",
        ), patch(
            "scripts.configure_api_pool.configure",
            return_value=settings,
        ), patch(
            "scripts.configure_api_pool._new_api_probe_menu",
            return_value=settings,
        ), patch(
            "builtins.input",
            side_effect=lambda _: next(answers),
        ), patch(
            "translator_cli.run_session",
            side_effect=enter_workflow_session,
        ), patch(
            "translator_cli.load_saved_provider_environment",
        ) as load_saved_profile:
            result = configure_api_pool_main(
                ["--interactive", "--line-mode"]
            )

            self.assertEqual(result, 0)
            self.assertEqual(
                os.environ["TRANSLATORAI_TEMP_API_SESSION"],
                "1",
            )
            load_saved_profile.assert_not_called()

        child_environment = provider_runner.call_args.kwargs["env"]
        self.assertEqual(
            json.loads(child_environment[POOL_ENV]),
            pool,
        )
        self.assertEqual(
            child_environment["INITIAL_MODEL"],
            "pool:main",
        )
        self.assertEqual(
            child_environment["TRANSLATORAI_POOL_KEY_MAIN"],
            "synthetic-only-key",
        )
        self.assertNotIn(
            "TRANSLATORAI_TEMP_API_SESSION",
            child_environment,
        )

    def test_interactive_saved_new_profile_defers_activation(self):
        import translator_cli

        settings = (
            {"main": {}},
            {"INITIAL_MODEL": "main"},
            "",
            {"pool-main": ["source_text"]},
            {"main": "synthetic-only-key"},
            None,
        )
        answers = iter(("yes", "yes"))
        output = io.StringIO()

        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ,
            {},
            clear=True,
        ), patch(
            "scripts.configure_api_pool._persistent_profile_path",
            return_value=Path(directory) / "api-pool.json",
        ), patch(
            "scripts.configure_api_pool.configure",
            return_value=settings,
        ), patch(
            "scripts.configure_api_pool._new_api_probe_menu",
            return_value=settings,
        ), patch(
            "scripts.configure_api_pool.save_profile",
        ) as save_profile, patch(
            "scripts.configure_api_pool.load_profile",
        ) as load_saved_profile, patch(
            "scripts.configure_api_pool.activate",
        ) as activate_pool, patch(
            "builtins.input",
            side_effect=lambda _: next(answers),
        ), patch(
            "sys.stdout",
            new=output,
        ), patch(
            "translator_cli.run_session",
            return_value=0,
        ) as run_session:
            result = configure_api_pool_main(
                ["--interactive", "--line-mode"]
            )

            self.assertEqual(result, 0)
            self.assertNotIn(POOL_ENV, os.environ)
            self.assertNotIn(
                "TRANSLATORAI_POOL_KEY_MAIN",
                os.environ,
            )
            self.assertNotIn(
                "TRANSLATORAI_TEMP_API_SESSION",
                os.environ,
            )

        save_profile.assert_called_once()
        load_saved_profile.assert_not_called()
        activate_pool.assert_not_called()
        run_session.assert_called_once_with(line_mode=True)
        self.assertIn(
            "已保存配置和系统凭据",
            output.getvalue(),
        )

    def test_clear_all_removes_profile_and_referenced_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            refs = [
                "TranslatorAI/API/" + uuid.uuid4().hex,
                "TranslatorAI/Embedding/" + uuid.uuid4().hex,
                "TranslatorAI/Decision/" + uuid.uuid4().hex,
            ]
            path.write_text(json.dumps({
                "pool": {"main": {"credential_ref": refs[0]}},
                "embedding": {"credential_ref": refs[1]},
                "decision": {"credential_ref": refs[2]},
            }), encoding="utf-8")
            with patch("api_pool_store.delete_secret") as delete:
                self.assertTrue(clear_profile(path=path))
            self.assertFalse(path.exists())
            self.assertEqual([call.args[0] for call in delete.call_args_list], refs)
            self.assertFalse(clear_profile(path=path))

    def test_clear_all_with_missing_profile_directory_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing" / "api-pool.json"
            self.assertFalse(clear_profile(path=path))

    def test_clear_all_resumes_pending_cleanup_after_credential_delete_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            refs = [
                "TranslatorAI/API/" + uuid.uuid4().hex,
                "TranslatorAI/Embedding/" + uuid.uuid4().hex,
            ]
            path.write_text(
                json.dumps(
                    {
                        "pool": {"main": {"credential_ref": refs[0]}},
                        "embedding": {"credential_ref": refs[1]},
                    }
                ),
                encoding="utf-8",
            )
            backup = path.with_name(
                f"{path.stem}.v6-protocol-{uuid.uuid4().hex}.backup.json"
            )
            backup.write_text(
                json.dumps({"pool": {"old": {"credential_ref": refs[0]}}}),
                encoding="utf-8",
            )
            fail_once = {refs[1]}
            deleted = set()

            def delete_secret(ref):
                if ref in fail_once:
                    fail_once.remove(ref)
                    raise OSError("synthetic credential delete failure")
                deleted.add(ref)

            with patch(
                "api_pool_store.delete_secret",
                side_effect=delete_secret,
            ):
                with self.assertRaisesRegex(
                    CredentialStoreError,
                    "待处理记录",
                ):
                    clear_profile(path=path)

                self.assertFalse(path.exists())
                pending_files = list(
                    Path(directory).glob(".api-pool.json.clear-*")
                )
                self.assertEqual(len(pending_files), 1)
                self.assertTrue(backup.exists())

                self.assertTrue(clear_profile(path=path))

            self.assertEqual(deleted, set(refs))
            self.assertFalse(pending_files[0].exists())
            self.assertFalse(backup.exists())
            self.assertFalse(clear_profile(path=path))

    def test_clear_all_cli_retries_pending_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            ref = "TranslatorAI/API/" + uuid.uuid4().hex
            path.write_text(
                json.dumps({"pool": {"main": {"credential_ref": ref}}}),
                encoding="utf-8",
            )
            fail_once = True

            def delete_secret(_ref):
                nonlocal fail_once
                if fail_once:
                    fail_once = False
                    raise OSError("synthetic credential delete failure")

            with patch(
                "api_pool_store.default_profile_path",
                return_value=path,
            ), patch(
                "scripts.configure_api_pool.default_profile_path",
                return_value=path,
            ), patch(
                "api_pool_store.delete_secret",
                side_effect=delete_secret,
            ):
                self.assertEqual(
                    configure_api_pool_main(["--clear-all"]),
                    1,
                )
                self.assertFalse(path.exists())
                self.assertEqual(
                    len(list(Path(directory).glob(".api-pool.json.clear-*"))),
                    1,
                )
                self.assertEqual(
                    configure_api_pool_main(["--clear-all"]),
                    0,
                )

            self.assertEqual(
                list(Path(directory).glob(".api-pool.json.clear-*")),
                [],
            )

    def test_api_wizard_retries_obsolete_credentials_after_profile_replace(self):
        pool = {
            "main": {
                "base_url": "https://old.test/v1",
                "model": "old-model",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
        }
        assignments = {role: "main" for role, _, _ in ROLES}
        grants = {
            "pool-main": ["book_knowledge", "source_text", "translation_text"]
        }
        vault = {}
        fail_once = set()

        def delete_secret(ref):
            if ref in fail_once:
                fail_once.remove(ref)
                raise OSError("synthetic credential delete failure")
            vault.pop(ref, None)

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
                side_effect=delete_secret,
            ):
                save_profile(
                    pool,
                    assignments,
                    "",
                    grants,
                    {"main": "synthetic-old-key"},
                    validate_provider_base_url,
                    path=path,
                    profile_version=6,
                )
                old_profile = json.loads(path.read_text(encoding="utf-8"))
                old_ref = old_profile["pool"]["main"]["credential_ref"]
                fail_once.add(old_ref)

                new_pool = {
                    "main": {
                        **pool["main"],
                        "base_url": "https://new.test/v1",
                        "model": "new-model",
                    }
                }
                with self.assertRaisesRegex(
                    CredentialStoreError,
                    "新 API 配置已保存",
                ):
                    replace_profile(
                        new_pool,
                        assignments,
                        "",
                        grants,
                        {"main": "synthetic-new-key"},
                        validate_provider_base_url,
                        path=path,
                        profile_version=6,
                    )

                cleanup_records = list(
                    Path(directory).glob(".api-pool.json.cleanup-*.json")
                )
                self.assertEqual(len(cleanup_records), 1)
                self.assertIn(old_ref, vault)
                self.assertEqual(
                    load_profile(validate_provider_base_url, path=path)[4],
                    {"main": "synthetic-new-key"},
                )

                with patch(
                    "scripts.configure_api_pool._persistent_profile_path",
                    return_value=path,
                ), patch(
                    "builtins.input",
                    side_effect=["yes", "no"],
                ), patch(
                    "scripts.configure_api_pool.activate",
                ), patch.dict(os.environ, {}, clear=True):
                    self.assertEqual(configure_api_pool_main([]), 0)

                self.assertNotIn(old_ref, vault)
                self.assertEqual(
                    load_profile(validate_provider_base_url, path=path)[4],
                    {"main": "synthetic-new-key"},
                )
                self.assertEqual(
                    list(
                        Path(directory).glob(
                            ".api-pool.json.cleanup-*.json"
                        )
                    ),
                    [],
                )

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

    def test_pool_route_rejects_invalid_model_ids(self):
        invalid_model_ids = (
            "model-\x01",
            "model-\x1f",
            "model-\x7f",
            "m" * 257,
        )
        for model in invalid_model_ids:
            with self.subTest(model=repr(model)), patch.dict(
                os.environ,
                {
                    POOL_ENV: json.dumps(
                        {
                            "main": {
                                "base_url": "https://provider.test/v1",
                                "model": model,
                            },
                        }
                    ),
                },
                clear=True,
            ):
                with self.assertRaisesRegex(
                    ValueError,
                    "requires a model ID",
                ):
                    resolve_pool_route("pool:main")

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

    def test_model_origin_metadata_rejects_credential_like_values_before_save(self):
        cases = (
            ("Synthetic Provider", "api_key=SYNTHETIC-SENTINEL"),
            ("Synthetic Provider", "Authorization: Bearer SYNTHETIC-SENTINEL"),
            ("Synthetic Provider", "Bearer SYNTHETIC-SENTINEL"),
            ("sk-SYNTHETIC" + "A" * 20, "Synthetic source document"),
            (
                "Synthetic Provider",
                "TranslatorAI/API/" + "a" * 32,
            ),
        )
        for producer, evidence in cases:
            answers = (
                "overseas",
                producer,
                evidence,
                "2026-11-24",
            )
            with self.subTest(producer=producer, evidence=evidence), patch(
                "builtins.input",
                side_effect=answers,
            ):
                with self.assertRaisesRegex(ValueError, "疑似包含凭据") as raised:
                    _collect_model_origin("API synthetic")
            self.assertNotIn("SYNTHETIC-SENTINEL", str(raised.exception))

        pool = {
            "main": {
                "base_url": "https://main.test/v1",
                "model": "model-a",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "overseas",
                "model_producer": "Synthetic Provider",
                "model_origin_evidence": "access_token=SYNTHETIC-SENTINEL",
                "model_origin_verified_at": "2026-11-24",
            }
        }
        assignments = {
            role: "main"
            for role, _title, _description in ROLES
        }
        grants = {
            "pool-main": ["book_knowledge", "source_text", "translation_text"]
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with patch("api_pool_store.write_secret") as write_secret:
                with self.assertRaisesRegex(ValueError, "疑似包含凭据"):
                    save_profile(
                        pool,
                        assignments,
                        "",
                        grants,
                        {"main": "synthetic-key"},
                        validate_provider_base_url,
                        path=path,
                        profile_version=6,
                    )
            write_secret.assert_not_called()
            self.assertFalse(path.exists())

    def test_pool_route_accepts_all_supported_generation_protocols(self):
        from api_protocols import SUPPORTED_GENERATION_PROTOCOLS

        for protocol in SUPPORTED_GENERATION_PROTOCOLS:
            with self.subTest(protocol=protocol):
                pool = {
                    "main": {
                        "base_url": "https://provider.test/v1",
                        "model": "model-a",
                        "protocol": protocol,
                    },
                }
                with patch.dict(
                    os.environ,
                    {POOL_ENV: json.dumps(pool)},
                    clear=True,
                ):
                    self.assertEqual(
                        resolve_pool_route("pool:main")["protocol"],
                        protocol,
                    )

    def test_v6_profiles_round_trip_each_supported_generation_protocol(self):
        from api_protocols import SUPPORTED_GENERATION_PROTOCOLS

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
            ]
        }

        for protocol in SUPPORTED_GENERATION_PROTOCOLS:
            with self.subTest(protocol=protocol), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "api-pool.json"
                vault = {}
                with patch(
                    "api_pool_store.write_secret",
                    side_effect=lambda ref, value: vault.__setitem__(ref, value),
                ), patch(
                    "api_pool_store.read_secret",
                    side_effect=lambda ref: vault[ref],
                ):
                    save_profile(
                        {
                            "main": {
                                "base_url": "https://provider.test/v1",
                                "model": "model-a",
                                "protocol": protocol,
                            }
                        },
                        assignments,
                        "",
                        grants,
                        {"main": "synthetic-key"},
                        validate_provider_base_url,
                        path=path,
                        profile_version=6,
                    )
                    loaded = load_profile(
                        validate_provider_base_url,
                        path=path,
                    )

                self.assertEqual(loaded[0]["main"]["protocol"], protocol)
                self.assertEqual(loaded[4], {"main": "synthetic-key"})
                self.assertNotIn("synthetic-key", path.read_text(encoding="utf-8"))

    def test_pool_route_rejects_unknown_generation_protocol(self):
        pool = {
            "main": {
                "base_url": "https://provider.test/v1",
                "model": "model-a",
                "protocol": "unknown-protocol",
            },
        }
        with patch.dict(
            os.environ,
            {POOL_ENV: json.dumps(pool)},
            clear=True,
        ):
            with self.assertRaisesRegex(
                ValueError,
                "generation protocol is not supported",
            ):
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
                side_effect=["yes", "yes", "no", "no", "no"],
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
        with (
            patch.dict(os.environ, {POOL_ENV: json.dumps(pool)}, clear=True),
            patch.object(
                Config,
                "PROVIDER_DATA_POLICY",
                {"pool-primary": frozenset({"source_text"})},
            ),
            patch("api_pool.model_origin_class_for_provider", return_value="overseas"),
            patch("pipeline.get_openai_client", return_value=client),
        ):
            result = await UnifiedAgent(
                "pool:primary",
                "instruction",
                data_categories=["source_text"],
            )._call_primary("x", "y")
        self.assertEqual(result, "ok")
        self.assertEqual(client.chat.completions.create.await_args.kwargs["model"], "vendor-model")

    async def test_reasoning_effort_is_forwarded_with_each_protocol_contract(self):
        protocol_fields = {
            "openai-compatible-chat": ("extra_body", {"reasoning_effort": "high"}),
            "openai-responses": ("native_reasoning_effort", "high"),
            "anthropic-messages": ("native_reasoning_effort", "high"),
            "google-interactions": ("native_reasoning_effort", "high"),
        }
        for protocol, (option, expected) in protocol_fields.items():
            with self.subTest(protocol=protocol):
                pool = {
                    "main": {
                        "base_url": "https://provider.test/v1",
                        "model": "synthetic-model",
                        "protocol": protocol,
                    "model_origin_class": "overseas",
                    "model_producer": "Synthetic provider",
                    "model_origin_evidence": "synthetic test fixture",
                    "model_origin_verified_at": "2026-11-28",
                    }
                }
                response = MagicMock()
                response.choices[0].finish_reason = "stop"
                response.choices[0].message.content = "synthetic response"
                client = MagicMock()
                client.chat.completions.create = AsyncMock(
                    return_value=response
                )
                with (
                    patch.dict(
                        os.environ,
                        {POOL_ENV: json.dumps(pool)},
                        clear=True,
                    ),
                    patch.object(
                        Config,
                        "PROVIDER_DATA_POLICY",
                        {"pool-main": frozenset({"source_text"})},
                    ),
                    patch("pipeline.get_api_key", return_value="synthetic-key"),
                    patch(
                        "pipeline.get_openai_client",
                        return_value=client,
                    ),
                    patch(
                        "api_pool_runtime.build_runtime_reasoning_request_options",
                        return_value={option: expected},
                    ) as build_reasoning_options,
                ):
                    result = await UnifiedAgent(
                        "pool:main",
                        "instruction",
                        data_categories=["source_text"],
                        reasoning_role="INITIAL_MODEL",
                    )._call_primary("synthetic prompt", "synthetic system")

                self.assertEqual(result, "synthetic response")
                request = client.chat.completions.create.await_args.kwargs
                self.assertEqual(request[option], expected)
                build_reasoning_options.assert_called_once_with(
                    role="INITIAL_MODEL",
                    provider_id="pool-main",
                    request_model="synthetic-model",
                    endpoint="https://provider.test/v1",
                    protocol=protocol,
                )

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
        error = APIConnectionError(request=SimpleNamespace(headers={}))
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
            "TRANSLATION_RUN_ID", "SOURCE_INPUT_MAP",
            "REQUIRE_REVIEWED_STORY_SUMMARY",
            "EXPECTED_BOOK_BUNDLE", "REQUIRE_REVIEWED_CHAPTER_KNOWLEDGE",
            "REQUIRE_REVIEWED_GLOSSARY", "ALLOW_UNREVIEWED_TM",
            "INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL",
            "ANNOTATION_MODEL", "KNOWLEDGE_MODEL", "KNOWLEDGE_REVIEW_MODEL",
            "REWORK_MODEL",
            "REFLECTION_MODEL",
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
            "main", "main", "main", "main", "main", "main", "main", "main",
            "main",
            "", "no", "backup",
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
            with self.assertRaisesRegex(PermissionError, "origin is unknown"):
                validate_provider_configuration()
            self.assertEqual(os.environ["INITIAL_MODEL"], "pool:main")
            self.assertEqual(Config.INITIAL_MODEL, "pool:main")
            self.assertEqual(Config.PROOFREAD_MODEL, "pool:main")
            self.assertEqual(Config.STYLE_MODEL, "pool:main")
            self.assertEqual(Config.ANNOTATION_MODEL, "pool:main")
            self.assertEqual(Config.KNOWLEDGE_MODEL, "pool:main")
            self.assertEqual(Config.KNOWLEDGE_REVIEW_MODEL, "pool:main")
            self.assertEqual(Config.REWORK_MODEL, "pool:main")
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
            "main", "main", "main", "main", "main", "main", "main", "main",
            "main",
            "review", "",
            "yes", "yes", "no",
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

    def test_initial_wizard_can_bind_and_save_overseas_complex_proofreader(self):
        answers = iter(
            [
                "main",
                "https://main.test/v1",
                "main-model",
                "complex",
                "https://complex.test/v1",
                "complex-model",
                "",
                "yes",
                "overseas",
                "Synthetic Provider",
                "synthetic source evidence",
                "2026-11-27",
                "yes",
                "yes",
                "no",
            ]
        )
        selections = iter(
            [
                *("main" for _ in ROLES),
                "",
                "complex",
                "",
            ]
        )
        keys = {
            "main": "synthetic-main-key",
            "complex": "synthetic-complex-key",
        }
        with patch(
            "builtins.input",
            side_effect=lambda _: next(answers),
        ), patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda *_args, **_kwargs: next(selections),
        ), patch(
            "getpass.getpass",
            side_effect=lambda prompt: keys[
                "complex" if "complex" in prompt else "main"
            ],
        ):
            settings = configure()

        self.assertEqual(
            settings[1]["COMPLEX_PROOFREAD_MODEL"],
            "complex",
        )
        self.assertEqual(
            settings[0]["complex"]["model_origin_class"],
            "overseas",
        )
        self.assertEqual(
            settings[3]["pool-complex"],
            ["book_knowledge", "source_text", "translation_text"],
        )
        self.assertEqual(set(settings[4]), {"main", "complex"})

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
                    *settings[:5],
                    validate_provider_base_url,
                    embedding=settings[5],
                    reasoning_intents={},
                    path=path,
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                loaded = load_profile(validate_provider_base_url, path=path)

        self.assertEqual(profile["version"], CURRENT_PROFILE_VERSION)
        self.assertEqual(
            loaded[1]["COMPLEX_PROOFREAD_MODEL"],
            "complex",
        )
        self.assertEqual(
            loaded[3]["pool-complex"],
            ["book_knowledge", "source_text", "translation_text"],
        )

    def test_initial_wizard_skips_complex_route_when_origin_is_not_overseas(self):
        answers = iter(
            [
                "main",
                "https://main.test/v1",
                "main-model",
                "candidate",
                "https://candidate.test/v1",
                "candidate-model",
                "",
                "yes",
                "domestic",
                "Synthetic Provider",
                "synthetic source evidence",
                "2026-11-27",
                "yes",
                "no",
            ]
        )
        selections = iter(
            [
                *("main" for _ in ROLES),
                "",
                "candidate",
                "",
            ]
        )
        with patch(
            "builtins.input",
            side_effect=lambda _: next(answers),
        ), patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda *_args, **_kwargs: next(selections),
        ), patch(
            "getpass.getpass",
            return_value="synthetic-main-key",
        ):
            settings = configure()

        self.assertNotIn("COMPLEX_PROOFREAD_MODEL", settings[1])
        self.assertEqual(settings[0]["main"]["model_origin_class"], "unknown")
        self.assertEqual(set(settings[0]), {"main"})
        self.assertEqual(set(settings[4]), {"main"})

    def test_wizard_only_offers_eligible_reviewer_and_fallback_routes(self):
        api_selections = iter(
            (
                "main", "main", "main", "main", "writer",
                "main", "main", "main", "main", "", "",
            )
        )
        selector_calls = []
        answers = iter(
            (
                "main",
                "https://main.test/v1",
                "main-model",
                "writer",
                "https://writer.test/v1",
                "writer-model",
                "",
                "no",
                "yes",
                "yes",
                "no",
            )
        )

        def select(prompt, options, **kwargs):
            selector_calls.append((prompt, options))
            return next(api_selections)

        with patch(
            "scripts.configure_api_pool.select_option",
            side_effect=select,
        ), patch(
            "builtins.input",
            side_effect=lambda _: next(answers),
        ), patch(
            "getpass.getpass",
            side_effect=("synthetic-main-key", "synthetic-writer-key"),
        ):
            _, assignments, fallback, _, _, _ = configure()

        self.assertNotIn("FINAL_REVIEW_MODEL", assignments)
        self.assertEqual(fallback, "")
        self.assertEqual(
            selector_calls[-2][1],
            [("", "暂不配置终审")],
        )
        self.assertEqual(
            selector_calls[-1][1],
            [("", "不配置备用 API")],
        )

    def test_saved_api_add_can_bind_an_eligible_reviewer(self):
        settings = self._saved_api_assignment_settings()
        selector_calls = []
        selections = iter(
            (*("main" for _ in ROLES), "new", "", "")
        )
        saved = object()
        with patch(
            "scripts.configure_api_pool.get_profile_version",
            return_value=6,
        ), patch(
            "scripts.configure_api_pool._select_generation_protocol",
            return_value="anthropic-messages",
        ), patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda prompt, pool, **kwargs: (
                selector_calls.append((prompt, pool)) or next(selections)
            ),
        ), patch(
            "builtins.input",
            side_effect=(
                "new",
                "https://new.test/v1",
                "new-review-model",
                "yes",
                "yes",
            ),
        ), patch(
            "getpass.getpass",
            return_value="synthetic-new-key",
        ), patch(
            "scripts.configure_api_pool._save_managed_profile",
            return_value=saved,
        ) as save_profile:
            result = _add_saved_api(
                Path("synthetic-profile.json"),
                settings,
            )

        self.assertIs(result, saved)
        self.assertEqual(
            set(selector_calls[-3][1]),
            {"new", "secondary"},
        )
        self.assertEqual(set(selector_calls[-2][1]), set())
        self.assertEqual(set(selector_calls[-1][1]), {"secondary"})
        saved_assignments = save_profile.call_args.args[2]
        self.assertEqual(saved_assignments["FINAL_REVIEW_MODEL"], "new")
        self.assertEqual(save_profile.call_args.args[3], "")
        self.assertEqual(
            save_profile.call_args.args[1]["new"]["model_origin_class"],
            "unknown",
        )
        self.assertEqual(
            save_profile.call_args.args[1]["new"]["model_producer"],
            "",
        )
        self.assertEqual(
            save_profile.call_args.args[1]["new"]["protocol"],
            "anthropic-messages",
        )

    def test_saved_api_reassignment_filters_reviewer_and_fallback_choices(self):
        settings = list(self._saved_api_assignment_settings())
        settings[0] = {
            "main": settings[0]["main"],
            "review": {
                "base_url": "https://review.test/v1",
                "model": "review-model",
            },
            "backup": {
                "base_url": "https://backup.test/v1",
                "model": "backup-model",
            },
        }
        selector_calls = []
        selections = iter((*("main" for _ in ROLES), "review", "", "backup"))
        saved = object()
        with patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda prompt, pool, **kwargs: (
                selector_calls.append((prompt, pool)) or next(selections)
            ),
        ), patch(
            "builtins.input",
            side_effect=("yes", "yes", "yes"),
        ), patch(
            "scripts.configure_api_pool._save_managed_profile",
            return_value=saved,
        ) as save_profile:
            result = _reassign_saved_api_roles(
                Path("synthetic-profile.json"),
                settings,
            )

        self.assertIs(result, saved)
        self.assertEqual(set(selector_calls[-3][1]), {"review", "backup"})
        self.assertEqual(set(selector_calls[-2][1]), set())
        self.assertEqual(set(selector_calls[-1][1]), {"backup"})
        saved_assignments = save_profile.call_args.args[2]
        self.assertEqual(saved_assignments["FINAL_REVIEW_MODEL"], "review")
        self.assertEqual(save_profile.call_args.args[3], "backup")

    def test_api_removal_filters_primary_replacement_against_reviewer(self):
        settings = list(self._saved_api_assignment_settings())
        settings[0] = {
            "main": settings[0]["main"],
            "review": {
                "base_url": "https://review.test/v1",
                "model": "review-model",
            },
            "backup": {
                "base_url": "https://backup.test/v1",
                "model": "backup-model",
            },
        }
        settings[1] = {
            role: "backup"
            for role, _, _ in ROLES
        }
        settings[1]["INITIAL_MODEL"] = "main"
        settings[1]["FINAL_REVIEW_MODEL"] = "review"
        selector_calls = []
        selections = iter(("main", None))

        with patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda prompt, pool, **kwargs: (
                selector_calls.append((prompt, pool)) or next(selections)
            ),
        ):
            result = _remove_saved_api(
                Path("synthetic-profile.json"),
                settings,
            )

        self.assertIs(result, settings)
        self.assertEqual(set(selector_calls[1][1]), {"backup"})

    def test_api_removal_filters_reviewer_replacement_against_primary(self):
        settings = list(self._saved_api_assignment_settings())
        settings[0] = {
            "main": settings[0]["main"],
            "review": {
                "base_url": "https://review.test/v1",
                "model": "review-model",
            },
            "backup": {
                "base_url": "https://backup.test/v1",
                "model": "backup-model",
            },
        }
        settings[1]["FINAL_REVIEW_MODEL"] = "review"
        selector_calls = []
        selections = iter(("review", None))

        with patch(
            "scripts.configure_api_pool._select_api",
            side_effect=lambda prompt, pool, **kwargs: (
                selector_calls.append((prompt, pool)) or next(selections)
            ),
        ):
            result = _remove_saved_api(
                Path("synthetic-profile.json"),
                settings,
            )

        self.assertIs(result, settings)
        self.assertEqual(set(selector_calls[1][1]), {"backup"})

    def test_wizard_assigns_minimum_data_categories_per_role(self):
        slots = (
            "annotator",
            "knowledge",
            "knowledge-review",
            "metadata",
            "translator",
            "proofreader",
            "reworker",
            "reflector",
            "stylist",
        )
        answers = []
        for index, slot in enumerate(slots):
            answers.extend(
                [slot, f"https://{slot}.test/v1", f"model-{index}"]
            )
        answers.extend([
            "", *slots, "", "no", "",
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
                "KNOWLEDGE_REVIEW_MODEL": "knowledge-review",
                "METADATA_TRANSLATION_MODEL": "metadata",
                "INITIAL_MODEL": "translator",
                "PROOFREAD_MODEL": "proofreader",
                "REWORK_MODEL": "reworker",
                "REFLECTION_MODEL": "reflector",
                "STYLE_MODEL": "stylist",
            },
        )
        self.assertEqual(fallback, "")
        self.assertEqual(
            grants,
            {
                "pool-annotator": [
                    "book_knowledge",
                    "source_text",
                    "translation_text",
                ],
                "pool-knowledge": ["book_knowledge", "source_text"],
                "pool-knowledge-review": ["book_knowledge", "source_text"],
                "pool-metadata": ["source_text"],
                "pool-translator": [
                    "book_knowledge",
                    "source_text",
                    "translation_text",
                ],
                "pool-proofreader": [
                    "book_knowledge",
                    "source_text",
                    "translation_text",
                ],
                "pool-reworker": [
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

    def test_wizard_does_not_offer_shared_reviewer_route(self):
        answers = iter([
            "main", "https://main.test/v1", "translation-model",
            "writer", "https://writer.test/v1", "writer-model", "",
            "no",
            "yes", "yes", "no",
        ])
        selectors = iter(
            (
                "main", "main", "main", "main", "writer",
                "main", "main", "main", "main", "", "",
            )
        )
        selector_calls = []

        def select(prompt, options, **kwargs):
            selector_calls.append((prompt, options))
            return next(selectors)

        with patch(
            "scripts.configure_api_pool.select_option",
            side_effect=select,
        ), patch(
            "builtins.input",
            side_effect=lambda _: next(answers),
        ), patch(
            "getpass.getpass",
            side_effect=("synthetic-main-key", "synthetic-writer-key"),
        ):
            _, assignments, fallback, _, _, _ = configure()

        self.assertNotIn("FINAL_REVIEW_MODEL", assignments)
        self.assertEqual(fallback, "")
        self.assertEqual(
            selector_calls[-2][1],
            [("", "暂不配置终审")],
        )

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
             patch.object(Config, "STYLE_MODEL", None), \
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
                    profile_version=6,
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                settings = load_profile(validate_provider_base_url, path=path)

            self.assertEqual(profile["version"], 6)
            self.assertEqual(
                profile["pool"]["main"]["protocol"],
                "openai-compatible-chat",
            )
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

    def test_v5_protocol_migration_preserves_profile_backup_and_credentials(self):
        pool = {
            "main": {
                "base_url": "https://provider.test/v1",
                "model": "model-a",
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
            ), patch.dict(os.environ, {}, clear=True):
                save_profile(
                    pool,
                    assignments,
                    "",
                    grants,
                    {"main": "synthetic-key"},
                    validate_provider_base_url,
                    path=path,
                    profile_version=5,
                )
                old_bytes = path.read_bytes()
                old_settings = load_profile(
                    validate_provider_base_url,
                    path=path,
                )
                self.assertNotIn(
                    "protocol",
                    json.loads(old_bytes)["pool"]["main"],
                )
                self.assertEqual(
                    old_settings[0]["main"]["protocol"],
                    "openai-compatible-chat",
                )

                settings, backup_path = upgrade_profile_protocol(
                    validate_url=validate_provider_base_url,
                    path=path,
                )

                upgraded = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(upgraded["version"], 6)
                self.assertEqual(
                    upgraded["pool"]["main"]["protocol"],
                    "openai-compatible-chat",
                )
                self.assertEqual(
                    backup_path.read_bytes(),
                    old_bytes,
                )
                self.assertEqual(
                    settings[4],
                    {"main": "synthetic-key"},
                )
                self.assertEqual(
                    load_profile(
                        validate_provider_base_url,
                        path=backup_path,
                    )[4],
                    {"main": "synthetic-key"},
                )
                self.assertEqual(len(vault), 2)

                activate(*settings)
                self.assertEqual(
                    resolve_pool_route("pool:main")["protocol"],
                    "openai-compatible-chat",
                )

    def test_v5_protocol_migration_failure_keeps_profile_and_old_credentials(self):
        pool = {
            "main": {
                "base_url": "https://provider.test/v1",
                "model": "model-a",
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
                    {"main": "synthetic-key"},
                    validate_provider_base_url,
                    path=path,
                    profile_version=5,
                )
                old_bytes = path.read_bytes()
                old_vault = dict(vault)

                with patch(
                    "api_pool_store.write_secret",
                    side_effect=OSError("synthetic credential write failure"),
                ):
                    with self.assertRaisesRegex(
                        OSError,
                        "synthetic credential write failure",
                    ):
                        upgrade_profile_protocol(
                            validate_url=validate_provider_base_url,
                            path=path,
                        )

                self.assertEqual(path.read_bytes(), old_bytes)
                self.assertEqual(vault, old_vault)
                self.assertEqual(
                    load_profile(
                        validate_provider_base_url,
                        path=path,
                    )[4],
                    {"main": "synthetic-key"},
                )

    def test_v6_save_rejects_unknown_generation_protocol_before_writing_key(self):
        pool = {
            "main": {
                "base_url": "https://provider.test/v1",
                "model": "model-a",
                "protocol": "unknown-protocol",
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
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with patch("api_pool_store.write_secret") as write_secret:
                with self.assertRaisesRegex(
                    ValueError,
                    "生成协议尚未实现",
                ):
                    save_profile(
                        pool,
                        assignments,
                        "",
                        grants,
                        {"main": "synthetic-key"},
                        validate_provider_base_url,
                        path=path,
                        profile_version=6,
                    )
            write_secret.assert_not_called()
            self.assertFalse(path.exists())

    def test_saved_api_manager_adds_edits_rotates_and_removes_with_role_rebinding(self):
        pool = {
            "main": {
                "base_url": "https://main.test/v1",
                "model": "main-model",
            },
            "backup": {
                "base_url": "https://backup.test/v1",
                "model": "backup-model",
            },
        }
        assignments = {
            "ANNOTATION_MODEL": "main",
            "KNOWLEDGE_MODEL": "main",
            "INITIAL_MODEL": "main",
            "PROOFREAD_MODEL": "backup",
            "REFLECTION_MODEL": "backup",
            "STYLE_MODEL": "backup",
        }
        grants = {
            "pool-main": ["book_knowledge", "source_text"],
            "pool-backup": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ],
        }
        keys = {"main": "synthetic-main-key", "backup": "synthetic-backup-key"}
        vault = {}
        selector_answers = iter(
            [
                "main",
                "main",
                "main",
                "main",
                "review",
                "backup",
                "backup",
                "backup",
                "backup",
                "",
                "",
                "",
                "review",
                "review",
                "review",
                "main",
            ]
        )
        prompt_answers = iter(
            [
                "review",
                "https://review.test/v1",
                "review-model",
                "yes",
                "yes",
                "yes",
                "https://review-edited.test/v1",
                "review-model-2",
                "yes",
                "yes",
                "yes",
                "yes",
                "yes",
            ]
        )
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
                    keys,
                    validate_provider_base_url,
                    path=path,
                    profile_version=6,
                )
                settings = load_profile(validate_provider_base_url, path=path)
                input_prompts = []

                def answer(prompt):
                    input_prompts.append(prompt)
                    return next(prompt_answers)

                with patch(
                    "scripts.configure_api_pool._select_api",
                    side_effect=lambda *args, **kwargs: next(selector_answers),
                ), patch(
                    "builtins.input",
                    side_effect=answer,
                ), patch(
                    "getpass.getpass",
                    side_effect=[
                        "synthetic-review-key",
                        "synthetic-review-updated-key",
                        "synthetic-rotated-key",
                    ],
                ):
                    settings = _add_saved_api(path, settings)
                    self.assertEqual(
                        settings[1]["INITIAL_MODEL"],
                        "review",
                    )
                    self.assertEqual(
                        settings[3]["pool-review"],
                        [
                            "book_knowledge",
                            "source_text",
                            "translation_text",
                        ],
                    )
                    self.assertEqual(
                        settings[0]["review"]["model_origin_class"],
                        "unknown",
                    )
                    self.assertEqual(
                        settings[0]["review"]["model_producer"],
                        "",
                    )
                    self.assertFalse(
                        any("模型生产方来源" in prompt for prompt in input_prompts)
                    )

                    settings = _edit_saved_api(path, settings)
                    self.assertEqual(
                        settings[0]["review"]["base_url"],
                        "https://review-edited.test/v1",
                    )
                    self.assertEqual(
                        settings[0]["review"]["model_origin_class"],
                        "unknown",
                    )
                    self.assertEqual(
                        settings[4]["review"],
                        "synthetic-review-updated-key",
                    )

                    settings = _rotate_saved_api_key(path, settings)
                    self.assertEqual(
                        settings[4]["review"],
                        "synthetic-rotated-key",
                    )

                    settings = _remove_saved_api(path, settings)

                profile = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(profile["version"], 14)
                self.assertEqual(set(profile["pool"]), {"main", "backup"})
                self.assertEqual(
                    profile["assignments"]["INITIAL_MODEL"],
                    "main",
                )
                self.assertEqual(
                    settings[4],
                    {
                        "main": "synthetic-main-key",
                        "backup": "synthetic-backup-key",
                    },
                )
                self.assertEqual(len(vault), 2)

    def test_saved_api_manager_can_register_and_clear_model_origin_evidence(self):
        pool = {
            "main": {
                "base_url": "https://main.test/v1",
                "model": "main-model",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            },
        }
        assignments = {
            role: "main"
            for role, _title, _description in ROLES
        }
        grants = {
            "pool-main": [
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
                    {"main": "synthetic-main-key"},
                    validate_provider_base_url,
                    path=path,
                    profile_version=6,
                )

                with patch(
                    "scripts.configure_api_pool.select_option",
                    side_effect=("origin", "use", "origin", "use"),
                ), patch(
                    "scripts.configure_api_pool._select_api",
                    return_value="main",
                ), patch(
                    "builtins.input",
                    side_effect=(
                        "overseas",
                        "Synthetic Producer",
                        "synthetic source record",
                        "2026-11-23",
                        "yes",
                        "unknown",
                        "yes",
                    ),
                ):
                    settings = _manage_saved_profile(
                        path,
                        load_profile(
                            validate_provider_base_url,
                            path=path,
                        ),
                    )
                    self.assertEqual(
                        settings[0]["main"]["model_origin_class"],
                        "overseas",
                    )
                    self.assertEqual(
                        settings[0]["main"]["model_producer"],
                        "Synthetic Producer",
                    )
                    self.assertEqual(
                        settings[0]["main"]["model_origin_evidence"],
                        "synthetic source record",
                    )
                    self.assertEqual(settings[1], assignments)
                    self.assertEqual(settings[3], grants)
                    self.assertEqual(
                        settings[4],
                        {"main": "synthetic-main-key"},
                    )

                    settings = _manage_saved_profile(path, settings)

                self.assertEqual(
                    settings[0]["main"]["model_origin_class"],
                    "unknown",
                )
                self.assertEqual(
                    settings[0]["main"]["model_producer"],
                    "",
                )
                self.assertEqual(
                    settings[0]["main"]["model_origin_evidence"],
                    "",
                )
                self.assertEqual(
                    settings[0]["main"]["model_origin_verified_at"],
                    "",
                )
                profile_text = path.read_text(encoding="utf-8")
                self.assertNotIn("synthetic-main-key", profile_text)
                self.assertEqual(
                    load_profile(validate_provider_base_url, path=path)[4],
                    {"main": "synthetic-main-key"},
                )

    def test_saved_api_edit_failure_preserves_profile_and_credentials(self):
        pool = {
            "main": {
                "base_url": "https://main.test/v1",
                "model": "main-model",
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
                    {"main": "synthetic-main-key"},
                    validate_provider_base_url,
                    path=path,
                    profile_version=6,
                )
                settings = load_profile(validate_provider_base_url, path=path)
                old_bytes = path.read_bytes()
                old_vault = dict(vault)
                with patch(
                    "scripts.configure_api_pool._select_api",
                    return_value="main",
                ), patch(
                    "builtins.input",
                    side_effect=[
                        "https://changed.test/v1",
                        "changed-model",
                        "yes",
                        "no",
                        "yes",
                        "yes",
                    ],
                ), patch(
                    "api_pool_store.write_secret",
                    side_effect=OSError("synthetic write failure"),
                ):
                    with self.assertRaisesRegex(OSError, "synthetic write failure"):
                        _edit_saved_api(path, settings)

                self.assertEqual(path.read_bytes(), old_bytes)
                self.assertEqual(vault, old_vault)
                self.assertEqual(
                    load_profile(validate_provider_base_url, path=path)[4],
                    {"main": "synthetic-main-key"},
                )

    def test_saved_api_endpoint_change_rejection_preserves_existing_settings(self):
        pool = {
            "main": {
                "base_url": "https://main.test/v1",
                "model": "main-model",
                "protocol": "openai-compatible-chat",
            },
        }
        assignments = {role: "main" for role, _title, _description in ROLES}
        grants = {
            "pool-main": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ],
        }
        settings = (
            pool,
            assignments,
            "",
            grants,
            {"main": "synthetic-main-key"},
            None,
        )
        with patch(
            "scripts.configure_api_pool._select_api",
            return_value="main",
        ), patch(
            "builtins.input",
            side_effect=[
                "https://changed.test/v1",
                "changed-model",
                "no",
            ],
        ), patch("getpass.getpass") as get_key, patch(
            "scripts.configure_api_pool._save_managed_profile"
        ) as save_profile:
            result = _edit_saved_api(Path("unused-profile.json"), settings)

        self.assertIs(result, settings)
        get_key.assert_not_called()
        save_profile.assert_not_called()

    def test_saved_api_can_change_protocol_without_reauthorizing_endpoint(self):
        pool, assignments, fallback, grants, keys, embedding = (
            self._saved_api_assignment_settings()
        )
        pool["main"].update(
            {
                "model_origin_class": "overseas",
                "model_producer": "Synthetic Provider",
                "model_origin_evidence": "synthetic fixture",
                "model_origin_verified_at": "2026-11-25",
            }
        )
        settings = (pool, assignments, fallback, grants, keys, embedding)
        saved_settings = object()
        output = io.StringIO()
        with patch(
            "scripts.configure_api_pool._select_api",
            return_value="main",
        ), patch(
            "scripts.configure_api_pool._select_generation_protocol",
            return_value="openai-responses",
        ) as select_protocol, patch(
            "builtins.input",
            side_effect=[
                pool["main"]["base_url"],
                pool["main"]["model"],
                "yes",
            ],
        ), patch(
            "getpass.getpass"
        ) as get_key, patch(
            "scripts.configure_api_pool._save_managed_profile",
            return_value=saved_settings,
        ) as save_profile, patch("sys.stdout", new=output):
            result = _edit_saved_api(Path("unused-profile.json"), settings)

        self.assertIs(result, saved_settings)
        select_protocol.assert_called_once_with(
            default="openai-compatible-chat",
        )
        get_key.assert_not_called()
        saved_pool = save_profile.call_args.args[1]
        self.assertEqual(
            saved_pool["main"],
            {
                **pool["main"],
                "protocol": "openai-responses",
            },
        )
        self.assertEqual(save_profile.call_args.args[3], fallback)
        self.assertEqual(save_profile.call_args.args[4], grants)
        self.assertEqual(save_profile.call_args.args[5], keys)
        self.assertEqual(
            save_profile.call_args.args[6],
            embedding,
        )
        self.assertIn(
            "OpenAI-compatible Chat Completions -> OpenAI Responses",
            output.getvalue(),
        )
        self.assertIn("endpoint=保持", output.getvalue())
        self.assertIn("模型来源保持", output.getvalue())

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
                        "yes",
                        "yes",
                        *(
                            ""
                            for role, _, _ in ROLES
                            if role
                            not in {
                                "REWORK_MODEL",
                                "KNOWLEDGE_REVIEW_MODEL",
                                "METADATA_TRANSLATION_MODEL",
                            }
                        ),
                        "",
                        "yes",
                        "yes",
                        "no",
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
                self.assertEqual(upgraded["version"], 6)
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
                protocol_backup = next(
                    Path(directory).glob("api-pool.v5-protocol-*.backup.json")
                )
                self.assertEqual(
                    json.loads(protocol_backup.read_text(encoding="utf-8"))[
                        "version"
                    ],
                    5,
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
                self.assertEqual(
                    load_profile(validate_provider_base_url, path=path),
                    (
                        {
                            "main": {
                                **pool["main"],
                                "protocol": "openai-compatible-chat",
                            }
                        },
                        assignments,
                        "",
                        grants,
                        {"main": "secret-a"},
                        None,
                    ),
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                profile["pool"]["main"]["base_url"] = "https://other.test/v1"
                path.write_text(json.dumps(profile), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "绑定"):
                    load_profile(validate_provider_base_url, path=path)
                profile["pool"]["main"]["base_url"] = "http://remote.test/v1"
                path.write_text(json.dumps(profile), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_profile(validate_provider_base_url, path=path)

    def test_decision_profile_round_trip_replace_preserve_and_disable(self):
        settings = self._saved_api_assignment_settings()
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
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with (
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
            ):
                save_profile(
                    *settings[:5],
                    validate_provider_base_url,
                    embedding=settings[5],
                    decision=decision,
                    path=path,
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(profile["version"], 14)
                self.assertNotIn("synthetic-decision-key", path.read_text(encoding="utf-8"))
                first_ref = profile["decision"]["credential_ref"]
                self.assertEqual(
                    load_decision_binding(validate_provider_base_url, path=path)[
                        "api_key"
                    ],
                    "synthetic-decision-key",
                )

                loaded = load_profile(validate_provider_base_url, path=path)
                replace_profile(
                    *loaded[:5],
                    validate_provider_base_url,
                    embedding=loaded[5],
                    path=path,
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                second_ref = profile["decision"]["credential_ref"]
                self.assertEqual(profile["version"], 14)
                self.assertNotEqual(first_ref, second_ref)
                self.assertNotIn(first_ref, vault)
                self.assertEqual(
                    load_decision_binding(validate_provider_base_url, path=path)[
                        "api_key"
                    ],
                    "synthetic-decision-key",
                )

                loaded = load_profile(validate_provider_base_url, path=path)
                replace_profile(
                    *loaded[:5],
                    validate_provider_base_url,
                    embedding=loaded[5],
                    decision=None,
                    path=path,
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(profile["version"], 14)
                self.assertIsNone(profile["decision"])
                self.assertNotIn(second_ref, vault)
                self.assertIsNone(
                    load_decision_binding(validate_provider_base_url, path=path)
                )

    def test_decision_configuration_is_managed_from_saved_api_menu(self):
        settings = self._saved_api_assignment_settings()
        decision_responses = iter(
            (
                "yes",
                "paid",
                "yes",
                "overseas",
                "Synthetic Google",
                "synthetic evidence",
                "2026-11-25",
            )
        )
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with (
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
            ):
                save_profile(
                    *settings[:5],
                    validate_provider_base_url,
                    embedding=settings[5],
                    path=path,
                    profile_version=6,
                )
                with (
                    patch(
                        "scripts.configure_api_pool.select_option",
                        return_value="configure",
                    ),
                    patch(
                        "builtins.input",
                        side_effect=lambda _: next(decision_responses),
                    ),
                    patch(
                        "getpass.getpass",
                        return_value="synthetic-decision-key",
                    ),
                ):
                    updated = _manage_saved_decision(path, settings)

                profile = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(profile["version"], 14)
                self.assertEqual(
                    load_decision_binding(validate_provider_base_url, path=path)[
                        "api_key"
                    ],
                    "synthetic-decision-key",
                )
                decision_ref = profile["decision"]["credential_ref"]

                with (
                    patch(
                        "scripts.configure_api_pool.select_option",
                        return_value="disable",
                    ),
                    patch("builtins.input", return_value="yes"),
                ):
                    _manage_saved_decision(path, updated)

                profile = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(profile["version"], 14)
                self.assertIsNone(profile["decision"])
                self.assertNotIn(decision_ref, vault)

    def test_saved_decision_probe_requires_confirmation_and_preserves_profile(self):
        settings = self._saved_api_assignment_settings()
        profile = {
            "version": 11,
            "decision": {
                "model": "gemini-decision-1",
                "model_origin_class": "unknown",
            },
        }

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            path.write_text(json.dumps(profile), encoding="utf-8")
            original = path.read_bytes()
            output = io.StringIO()
            with (
                patch(
                    "scripts.configure_api_pool.select_option",
                    return_value="probe",
                ) as select_menu,
                patch("builtins.input", return_value="yes"),
                patch(
                    "scripts.configure_api_pool.load_decision_binding",
                    return_value={
                        "model": "gemini-decision-1",
                        "api_key": "synthetic-decision-key",
                    },
                ) as load_binding,
                patch(
                    "scripts.configure_api_pool.probe_gemini_decision",
                    return_value=SimpleNamespace(
                        response_model="gemini-decision-1",
                        latency_ms=1,
                        vector_dimensions=None,
                        prompt_tokens=42,
                        cached_input_tokens=9,
                        capabilities=("noul", "choice", "score"),
                    ),
                ) as probe,
                patch("sys.stdout", new=output),
            ):
                result = _manage_saved_decision(path, settings)

            self.assertIs(result, settings)
            self.assertIn(
                ("probe", "测试当前 Decision API 连接"),
                select_menu.call_args.args[1],
            )
            load_binding.assert_called_once_with(
                validate_provider_base_url,
                path=path,
            )
            probe.assert_called_once_with(
                "synthetic-decision-key",
                model_id="gemini-decision-1",
                confirmed_fixed_probe=True,
            )
            self.assertEqual(path.read_bytes(), original)
            self.assertNotIn("synthetic-decision-key", output.getvalue())
            self.assertIn(
                "SDK 报告输入 tokens：42（不是费用金额）",
                output.getvalue(),
            )
            self.assertIn(
                "SDK 可选 cached-token 字段（未列入公开契约）：9（兼容性遥测，不表示缓存能力或费用金额）",
                output.getvalue(),
            )
            self.assertIn(
                "已验证响应类型：noul, choice, score",
                output.getvalue(),
            )

    def test_gemini_decision_probe_summary_labels_missing_tokens_and_cost(self):
        output = io.StringIO()
        result = SimpleNamespace(
            response_model="gemini-decision-1",
            latency_ms=1,
            prompt_tokens=None,
            completion_tokens=None,
            vector_dimensions=None,
            cached_input_tokens=None,
            capabilities=("noul", "choice", "score"),
        )

        with patch("sys.stdout", new=output):
            _print_gemini_probe_result("Decision 1", result)

        self.assertIn(
            "SDK 报告输入 tokens：未返回（不是费用金额）",
            output.getvalue(),
        )
        self.assertIn(
            "SDK 可选 cached-token 字段（未列入公开契约）：未返回（兼容性遥测，不表示缓存能力或费用金额）",
            output.getvalue(),
        )

    def test_gemini_embedding_probe_summary_labels_preflight_tokens(self):
        output = io.StringIO()
        result = SimpleNamespace(
            response_model="gemini-embedding-2",
            latency_ms=1,
            prompt_tokens=None,
            completion_tokens=None,
            vector_dimensions=768,
        )

        with patch("sys.stdout", new=output):
            _print_gemini_probe_result("Embedding 2", result)

        self.assertIn(
            "countTokens 预检输入 tokens：未返回（不是费用金额）",
            output.getvalue(),
        )

    def test_declining_saved_decision_probe_does_not_load_credentials(self):
        settings = self._saved_api_assignment_settings()
        profile = {
            "version": 11,
            "decision": {
                "model": "gemini-decision-1",
                "model_origin_class": "unknown",
            },
        }

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            path.write_text(json.dumps(profile), encoding="utf-8")
            original = path.read_bytes()
            with (
                patch(
                    "scripts.configure_api_pool.select_option",
                    return_value="probe",
                ) as select_menu,
                patch("builtins.input", return_value="no"),
                patch(
                    "scripts.configure_api_pool.load_decision_binding"
                ) as load_binding,
                patch(
                    "scripts.configure_api_pool.probe_gemini_decision"
                ) as probe,
            ):
                result = _manage_saved_decision(path, settings)

            self.assertIs(result, settings)
            load_binding.assert_not_called()
            probe.assert_not_called()
            self.assertEqual(path.read_bytes(), original)

    def test_standalone_activation_loads_saved_decision_binding(self):
        settings = self._saved_api_assignment_settings()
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
        vault = {}
        answers = iter(("yes", "no"))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with (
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
            ):
                save_profile(
                    *settings[:5],
                    validate_provider_base_url,
                    embedding=settings[5],
                    decision=decision,
                    path=path,
                )
                with (
                    patch(
                        "scripts.configure_api_pool._persistent_profile_path",
                        return_value=path,
                    ),
                    patch(
                        "builtins.input",
                        side_effect=lambda _: next(answers),
                    ),
                    patch.dict(os.environ, {}, clear=True),
                ):
                    result = configure_api_pool_main([])
                    environment = dict(os.environ)

        self.assertEqual(result, 0)
        self.assertEqual(
            environment["TRANSLATORAI_DECISION_KEY"],
            "synthetic-decision-key",
        )
        config = json.loads(environment["TRANSLATORAI_DECISION_CONFIG"])
        self.assertEqual(config["model"], "gemini-decision-1")
        self.assertNotIn("api_key", config)
        policy = json.loads(environment["PROVIDER_DATA_POLICY"])
        self.assertEqual(
            policy["gemini-decision"],
            ["source_text", "translation_text"],
        )

    def test_saved_api_menu_routes_decision_configuration_action(self):
        settings = self._saved_api_assignment_settings()
        updated = object()
        with patch(
            "scripts.configure_api_pool.select_option",
            side_effect=("decision", "use"),
        ), patch(
            "scripts.configure_api_pool._manage_saved_decision",
            return_value=updated,
        ) as manage_decision:
            result = _manage_saved_profile(Path("synthetic-profile.json"), settings)

        self.assertIs(result, updated)
        manage_decision.assert_called_once_with(
            Path("synthetic-profile.json"),
            settings,
        )

    def test_saved_api_menu_routes_embedding_configuration_action(self):
        settings = self._saved_api_assignment_settings()
        updated = object()
        with patch(
            "scripts.configure_api_pool.select_option",
            side_effect=("embedding", "use"),
        ), patch(
            "scripts.configure_api_pool._manage_saved_embedding",
            return_value=updated,
        ) as manage_embedding:
            result = _manage_saved_profile(Path("synthetic-profile.json"), settings)

        self.assertIs(result, updated)
        manage_embedding.assert_called_once_with(
            Path("synthetic-profile.json"),
            settings,
        )

    def test_saved_embedding_can_rotate_and_disable_without_losing_decision(self):
        settings = self._saved_api_assignment_settings()
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "grants": ["source_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-25",
            "api_key": "synthetic-old-embedding-key",
        }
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
        replacement = {
            **embedding,
            "model": "gemini-embedding-2",
            "api_key": "synthetic-new-embedding-key",
        }
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with (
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
            ):
                save_profile(
                    *settings[:5],
                    validate_provider_base_url,
                    embedding=embedding,
                    decision=decision,
                    path=path,
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                old_embedding_ref = profile["embedding"]["credential_ref"]
                loaded = load_profile(validate_provider_base_url, path=path)

                with (
                    patch(
                        "scripts.configure_api_pool.select_option",
                        return_value="configure",
                    ),
                    patch(
                        "scripts.configure_api_pool._configure_embedding",
                        return_value=replacement,
                    ),
                ):
                    updated = _manage_saved_embedding(path, loaded)

                profile = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(profile["version"], 14)
                self.assertEqual(
                    load_embedding_binding(
                        validate_provider_base_url,
                        path=path,
                    )["api_key"],
                    "synthetic-new-embedding-key",
                )
                self.assertNotIn(old_embedding_ref, vault)
                self.assertEqual(
                    load_decision_binding(
                        validate_provider_base_url,
                        path=path,
                    )["api_key"],
                    "synthetic-decision-key",
                )
                self.assertEqual(updated[:5], settings[:5])

                embedding_ref = profile["embedding"]["credential_ref"]
                with (
                    patch(
                        "scripts.configure_api_pool.select_option",
                        return_value="disable",
                    ),
                    patch("builtins.input", return_value="yes"),
                ):
                    disabled = _manage_saved_embedding(path, updated)

                profile = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(profile["version"], 14)
                self.assertIsNone(profile["embedding"])
                self.assertNotIn(embedding_ref, vault)
                self.assertIsNone(
                    load_embedding_binding(
                        validate_provider_base_url,
                        path=path,
                    )
                )
                self.assertEqual(
                    load_decision_binding(
                        validate_provider_base_url,
                        path=path,
                    )["api_key"],
                    "synthetic-decision-key",
                )
                self.assertEqual(disabled[:5], settings[:5])

    def test_saved_gemini_embedding_probe_requires_confirmation_and_preserves_profile(self):
        settings = self._saved_api_assignment_settings()
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "output_dimensionality": 768,
            "model_origin_class": "unknown",
        }
        loaded = (*settings[:5], embedding)
        profile = {"version": 11, "embedding": embedding}

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            path.write_text(json.dumps(profile), encoding="utf-8")
            original = path.read_bytes()
            output = io.StringIO()
            with (
                patch(
                    "scripts.configure_api_pool.select_option",
                    return_value="probe",
                ) as select_menu,
                patch("builtins.input", return_value="yes"),
                patch(
                    "scripts.configure_api_pool.load_embedding_binding",
                    return_value={
                        **embedding,
                        "api_key": "synthetic-embedding-key",
                    },
                ) as load_binding,
                patch(
                    "scripts.configure_api_pool.probe_gemini_embedding",
                    return_value=SimpleNamespace(
                        response_model="gemini-embedding-2",
                        latency_ms=1,
                        vector_dimensions=768,
                        prompt_tokens=8,
                    ),
                ) as probe,
                patch("sys.stdout", new=output),
            ):
                result = _manage_saved_embedding(path, loaded)

            self.assertIs(result, loaded)
            self.assertIn(
                ("probe", "测试当前 Gemini Embedding 2 连接"),
                select_menu.call_args.args[1],
            )
            load_binding.assert_called_once_with(
                validate_provider_base_url,
                path=path,
            )
            probe.assert_called_once_with(
                "synthetic-embedding-key",
                model_id="gemini-embedding-2",
                output_dimensionality=768,
                confirmed_fixed_probe=True,
            )
            self.assertEqual(path.read_bytes(), original)
            self.assertNotIn("synthetic-embedding-key", output.getvalue())
            self.assertIn(
                "countTokens 预检输入 tokens：8（不是费用金额）",
                output.getvalue(),
            )

    def test_declining_saved_gemini_embedding_probe_does_not_load_credentials(self):
        settings = self._saved_api_assignment_settings()
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "model_origin_class": "unknown",
        }
        loaded = (*settings[:5], embedding)
        profile = {"version": 11, "embedding": embedding}

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            path.write_text(json.dumps(profile), encoding="utf-8")
            original = path.read_bytes()
            with (
                patch(
                    "scripts.configure_api_pool.select_option",
                    return_value="probe",
                ),
                patch("builtins.input", return_value="no"),
                patch(
                    "scripts.configure_api_pool.load_embedding_binding"
                ) as load_binding,
                patch(
                    "scripts.configure_api_pool.probe_gemini_embedding"
                ) as probe,
            ):
                result = _manage_saved_embedding(path, loaded)

            self.assertIs(result, loaded)
            load_binding.assert_not_called()
            probe.assert_not_called()
            self.assertEqual(path.read_bytes(), original)

    def test_keyboard_tui_can_run_saved_gemini_service_probes_without_profile_changes(
        self,
    ):
        base_settings = self._saved_api_assignment_settings()
        cases = (
            {
                "action": "decision",
                "menu_offset": 7,
                "profile": {
                    "version": 11,
                    "decision": {
                        "model": "gemini-decision-1",
                        "model_origin_class": "unknown",
                    },
                },
                "settings": base_settings,
                "binding_path": "scripts.configure_api_pool.load_decision_binding",
                "probe_path": "scripts.configure_api_pool.probe_gemini_decision",
                "binding": {
                    "model": "gemini-decision-1",
                    "api_key": "synthetic-decision-key",
                },
                "probe_result": SimpleNamespace(
                    response_model="gemini-decision-1",
                    latency_ms=1,
                    vector_dimensions=None,
                    prompt_tokens=42,
                    capabilities=("noul", "choice", "score"),
                ),
                "probe_args": (
                    "synthetic-decision-key",
                ),
                "probe_kwargs": {
                    "model_id": "gemini-decision-1",
                    "confirmed_fixed_probe": True,
                },
                "secret": "synthetic-decision-key",
            },
            {
                "action": "embedding",
                "menu_offset": 8,
                "profile": {
                    "version": 11,
                    "embedding": {
                        "provider": "gemini",
                        "protocol": "google-genai",
                        "model": "gemini-embedding-2",
                        "output_dimensionality": 768,
                        "model_origin_class": "unknown",
                    },
                },
                "settings": (
                    *base_settings[:5],
                    {
                        "provider": "gemini",
                        "protocol": "google-genai",
                        "model": "gemini-embedding-2",
                        "output_dimensionality": 768,
                        "model_origin_class": "unknown",
                    },
                ),
                "binding_path": "scripts.configure_api_pool.load_embedding_binding",
                "probe_path": "scripts.configure_api_pool.probe_gemini_embedding",
                "binding": {
                    "provider": "gemini",
                    "protocol": "google-genai",
                    "model": "gemini-embedding-2",
                    "output_dimensionality": 768,
                    "api_key": "synthetic-embedding-key",
                },
                "probe_result": SimpleNamespace(
                    response_model="gemini-embedding-2",
                    latency_ms=1,
                    vector_dimensions=768,
                    prompt_tokens=8,
                ),
                "probe_args": (
                    "synthetic-embedding-key",
                ),
                "probe_kwargs": {
                    "model_id": "gemini-embedding-2",
                    "output_dimensionality": 768,
                    "confirmed_fixed_probe": True,
                },
                "secret": "synthetic-embedding-key",
            },
        )

        for case in cases:
            with self.subTest(service=case["action"]):
                selector_keys = iter(
                    (
                        b"\x1b[B" * case["menu_offset"] + b"\r",
                        b"\x1b[B\r",
                        b"\r",
                    )
                )
                output = io.StringIO()

                def keyboard_select(title, options, *, default=None):
                    with create_pipe_input() as pipe:
                        pipe.send_bytes(next(selector_keys))
                        return interactive_selector.select_option(
                            title,
                            options,
                            default=default,
                            ui_input=pipe,
                            ui_output=DummyOutput(),
                        )

                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "api-pool.json"
                    path.write_text(
                        json.dumps(case["profile"]),
                        encoding="utf-8",
                    )
                    original = path.read_bytes()
                    with (
                        patch(
                            "scripts.configure_api_pool.select_option",
                            side_effect=keyboard_select,
                        ),
                        patch(
                            "interactive_selector.supports_keyboard_selector",
                            return_value=True,
                        ),
                        patch("builtins.input", return_value="yes"),
                        patch(
                            case["binding_path"],
                            return_value=case["binding"],
                        ) as load_binding,
                        patch(
                            case["probe_path"],
                            return_value=case["probe_result"],
                        ) as probe,
                        patch("sys.stdout", new=output),
                    ):
                        result = _manage_saved_profile(
                            path,
                            case["settings"],
                        )

                    self.assertIs(result, case["settings"])
                    load_binding.assert_called_once_with(
                        validate_provider_base_url,
                        path=path,
                    )
                    probe.assert_called_once_with(
                        *case["probe_args"],
                        **case["probe_kwargs"],
                    )
                    self.assertEqual(path.read_bytes(), original)
                    self.assertNotIn(case["secret"], output.getvalue())
                    if case["action"] == "decision":
                        self.assertIn(
                            "Noul、Choice、Score",
                            output.getvalue(),
                        )
                        self.assertIn(
                            "已验证响应类型：noul, choice, score",
                            output.getvalue(),
                        )
                        self.assertIn(
                            "SDK 报告输入 tokens：42（不是费用金额）",
                            output.getvalue(),
                        )

    def test_declining_saved_embedding_disable_preserves_profile(self):
        settings = self._saved_api_assignment_settings()
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "grants": ["source_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-25",
            "api_key": "synthetic-embedding-key",
        }
        loaded = (*settings[:5], embedding)
        with (
            patch(
                "scripts.configure_api_pool.select_option",
                return_value="disable",
            ),
            patch("builtins.input", return_value="no"),
            patch("scripts.configure_api_pool._save_managed_profile") as save,
        ):
            result = _manage_saved_embedding(
                Path("synthetic-profile.json"),
                loaded,
            )

        self.assertIs(result, loaded)
        save.assert_not_called()

    def test_declining_saved_embedding_reconfiguration_preserves_binding(self):
        settings = self._saved_api_assignment_settings()
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "grants": ["source_text"],
            "api_key": "synthetic-embedding-key",
        }
        loaded = (*settings[:5], embedding)
        with (
            patch(
                "scripts.configure_api_pool.select_option",
                return_value="configure",
            ),
            patch(
                "scripts.configure_api_pool._configure_embedding",
                return_value=None,
            ),
            patch("scripts.configure_api_pool._save_managed_profile") as save,
        ):
            result = _manage_saved_embedding(
                Path("synthetic-profile.json"),
                loaded,
            )

        self.assertIs(result, loaded)
        save.assert_not_called()

    def test_save_profile_rejects_control_character_model_before_writing_credentials(self):
        pool = {
            "main": {
                "base_url": "https://main.test/v1",
                "model": "model-\x1b",
            }
        }
        assignments = {
            role: "main"
            for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")
        }
        grants = {
            "pool-main": ["source_text", "translation_text", "book_knowledge"]
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pool.json"
            with patch("api_pool_store.write_secret") as write_secret:
                with self.assertRaisesRegex(ValueError, "模型 ID 无效"):
                    save_profile(
                        pool,
                        assignments,
                        "",
                        grants,
                        {"main": "synthetic-key"},
                        validate_provider_base_url,
                        path=path,
                    )
            write_secret.assert_not_called()
            self.assertFalse(path.exists())

    def test_save_profile_rejects_control_character_embedding_model_before_writing_credentials(self):
        pool = {
            "main": {
                "base_url": "https://main.test/v1",
                "model": "model-main",
            }
        }
        assignments = {
            role: "main"
            for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")
        }
        grants = {
            "pool-main": ["source_text", "translation_text", "book_knowledge"]
        }
        embedding = {
            "provider": "embed_primary",
            "protocol": "openai-compatible",
            "base_url": "https://embed.test/v1",
            "model": "embedding-\x1b",
            "grants": ["source_text"],
            "api_key": "synthetic-embedding-key",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pool.json"
            with patch("api_pool_store.write_secret") as write_secret:
                with self.assertRaisesRegex(ValueError, "嵌入模型 ID 无效"):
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
            write_secret.assert_not_called()
            self.assertFalse(path.exists())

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

    def test_save_profile_cleanup_failure_is_recoverable_without_active_profile(self):
        pool = {"main": {"base_url": "https://main.test/v1", "model": "model-a"}}
        assignments = {
            role: "main"
            for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")
        }
        grants = {"pool-main": ["source_text", "translation_text", "book_knowledge"]}
        vault = {}

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            real_replace = os.replace

            def fail_profile_replace(source, destination):
                if Path(destination) == path:
                    raise OSError("synthetic profile replace failure")
                return real_replace(source, destination)

            with patch(
                "api_pool_store.write_secret",
                side_effect=lambda ref, secret: vault.update({ref: secret}),
            ), patch(
                "api_pool_store.delete_secret",
                side_effect=OSError("synthetic credential cleanup failure"),
            ), patch(
                "api_pool_store.os.replace",
                side_effect=fail_profile_replace,
            ):
                with self.assertRaisesRegex(
                    CredentialStoreError,
                    "恢复记录",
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

            records = list(
                Path(directory).glob(".api-pool.json.cleanup-*.json")
            )
            self.assertEqual(len(records), 1)
            self.assertNotIn(
                "synthetic-key",
                records[0].read_text(encoding="utf-8"),
            )
            self.assertEqual(len(vault), 1)
            with patch(
                "api_pool_store.delete_secret",
                side_effect=lambda ref: vault.pop(ref, None),
            ), patch(
                "scripts.configure_api_pool._persistent_profile_path",
                return_value=path,
            ), patch(
                "scripts.configure_api_pool.configure",
                return_value=(
                    pool,
                    assignments,
                    "",
                    grants,
                    {"main": "synthetic-new-key"},
                    None,
                ),
            ), patch(
                "scripts.configure_api_pool.activate",
            ), patch(
                "builtins.input",
                return_value="no",
            ), patch.dict(os.environ, {}, clear=True):
                self.assertEqual(configure_api_pool_main([]), 0)

            self.assertEqual(vault, {})
            self.assertFalse(records[0].exists())
            self.assertFalse(path.exists())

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
                    (
                        {
                            "main": {
                                **pool["main"],
                                "protocol": "openai-compatible-chat",
                            }
                        },
                        assignments,
                        "",
                        grants,
                        {"main": "legacy-synthetic-key"},
                        None,
                    ),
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
                "paid",
                "yes",
                "0",
                "yes",
                "no",
            ],
        ), patch("getpass.getpass") as get_key:
            with self.assertRaises(PermissionError):
                _configure_embedding()
        get_key.assert_not_called()

    def test_gemini_embedding_wizard_records_paid_data_tier(self):
        with patch(
            "builtins.input",
            side_effect=[
                "yes",
                "1",
                "gemini-embedding-2",
                "paid",
                "yes",
                "3",
                "yes",
                "yes",
                "overseas",
                "Synthetic Google",
                "synthetic fixture",
                "2026-11-25",
            ],
        ), patch(
            "getpass.getpass",
            return_value="synthetic-embedding-key",
        ) as get_key:
            embedding = _configure_embedding()

        self.assertEqual(embedding["google_data_tier"], "paid")
        self.assertEqual(embedding["output_dimensionality"], 768)
        self.assertEqual(embedding["grants"], ["source_text"])
        get_key.assert_called_once()

    def test_gemini_embedding_wizard_accepts_custom_output_dimensions(self):
        with patch(
            "builtins.input",
            side_effect=[
                "yes",
                "1",
                "gemini-embedding-2",
                "paid",
                "yes",
                "4",
                "1024",
                "yes",
                "yes",
                "overseas",
                "Synthetic Google",
                "synthetic fixture",
                "2026-11-25",
            ],
        ), patch(
            "getpass.getpass",
            return_value="synthetic-embedding-key",
        ) as get_key:
            embedding = _configure_embedding()

        self.assertEqual(embedding["output_dimensionality"], 1024)
        self.assertEqual(embedding["google_data_tier"], "paid")
        self.assertEqual(embedding["grants"], ["source_text"])
        get_key.assert_called_once()

    def test_gemini_embedding_dimension_requires_confirmation_before_key(self):
        with patch(
            "builtins.input",
            side_effect=[
                "yes",
                "1",
                "gemini-embedding-2",
                "paid",
                "yes",
                "1",
                "no",
            ],
        ), patch("getpass.getpass") as get_key:
            with self.assertRaisesRegex(PermissionError, "未确认输出维度配置"):
                _configure_embedding()
        get_key.assert_not_called()

    def test_gemini_embedding_free_tier_requires_explicit_data_use_approval(self):
        with patch(
            "builtins.input",
            side_effect=["yes", "1", "gemini-embedding-2", "free", "no"],
        ), patch("getpass.getpass") as get_key:
            with self.assertRaisesRegex(PermissionError, "免费层数据用途"):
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

    def test_google_embedding_uses_profile_v8_and_preserves_unknown_tier(self):
        settings = self._saved_api_assignment_settings()
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "grants": ["source_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-25",
            "api_key": "synthetic-embedding-key",
        }
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with (
                patch(
                    "api_pool_store.write_secret",
                    side_effect=lambda ref, value: vault.update({ref: value}),
                ),
                patch(
                    "api_pool_store.read_secret",
                    side_effect=lambda ref: vault[ref],
                ),
            ):
                save_profile(
                    *settings[:5],
                    validate_provider_base_url,
                    embedding=embedding,
                    path=path,
                    profile_version=8,
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                loaded = load_profile(validate_provider_base_url, path=path)

        self.assertEqual(profile["version"], 8)
        self.assertEqual(profile["embedding"]["google_data_tier"], "unknown")
        self.assertEqual(loaded[5]["google_data_tier"], "unknown")

    def test_gemini_embedding_2_dimension_binding_round_trips_in_profile_v9(self):
        settings = self._saved_api_assignment_settings()
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "output_dimensionality": 1024,
            "grants": ["source_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-25",
            "api_key": "synthetic-embedding-key",
        }
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with (
                patch(
                    "api_pool_store.write_secret",
                    side_effect=lambda ref, value: vault.update({ref: value}),
                ),
                patch(
                    "api_pool_store.read_secret",
                    side_effect=lambda ref: vault[ref],
                ),
            ):
                save_profile(
                    *settings[:5],
                    validate_provider_base_url,
                    embedding=embedding,
                    path=path,
                    profile_version=9,
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                loaded = load_profile(validate_provider_base_url, path=path)
                loaded_binding = load_embedding_binding(
                    validate_provider_base_url,
                    path=path,
                )

        self.assertEqual(profile["version"], 9)
        self.assertEqual(profile["embedding"]["output_dimensionality"], 1024)
        self.assertEqual(loaded[5]["output_dimensionality"], 1024)
        self.assertEqual(loaded_binding["output_dimensionality"], 1024)
        self.assertEqual(loaded_binding["api_key"], "synthetic-embedding-key")

    def test_v10_rework_role_upgrade_preserves_google_bindings_and_legacy_routes(self):
        settings = self._saved_api_assignment_settings()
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
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with (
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
            ):
                save_profile(
                    *settings[:5],
                    validate_provider_base_url,
                    embedding=embedding,
                    decision=decision,
                    path=path,
                    profile_version=9,
                )
                old_profile = json.loads(path.read_text(encoding="utf-8"))
                loaded = load_profile(validate_provider_base_url, path=path)
                assignments = {
                    **loaded[1],
                    "REWORK_MODEL": "secondary",
                }
                grants = {
                    "pool-main": [
                        "book_knowledge",
                        "source_text",
                        "translation_text",
                    ],
                    "pool-secondary": [
                        "book_knowledge",
                        "source_text",
                        "translation_text",
                    ],
                }
                replace_profile(
                    loaded[0],
                    assignments,
                    loaded[2],
                    grants,
                    loaded[4],
                    validate_provider_base_url,
                    embedding=loaded[5],
                    path=path,
                    profile_version=10,
                )
                upgraded = json.loads(path.read_text(encoding="utf-8"))
                decision_binding = load_decision_binding(
                    validate_provider_base_url,
                    path=path,
                )
                embedding_binding = load_embedding_binding(
                    validate_provider_base_url,
                    path=path,
                )

        self.assertEqual(old_profile["version"], 9)
        self.assertEqual(upgraded["version"], 10)
        self.assertEqual(upgraded["assignments"]["REWORK_MODEL"], "secondary")
        self.assertEqual(
            {
                role: slot
                for role, slot in upgraded["assignments"].items()
                if role != "REWORK_MODEL"
            },
            old_profile["assignments"],
        )
        self.assertEqual(decision_binding["api_key"], "synthetic-decision-key")
        self.assertEqual(embedding_binding["api_key"], "synthetic-embedding-key")
        self.assertEqual(embedding_binding["output_dimensionality"], 768)

    def test_v10_to_v11_knowledge_review_assignment_is_explicit_and_narrowly_granted(self):
        settings = self._saved_api_assignment_settings()
        assignments = {**settings[1], "REWORK_MODEL": "main"}
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with (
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
            ):
                save_profile(
                    settings[0],
                    assignments,
                    settings[2],
                    settings[3],
                    settings[4],
                    validate_provider_base_url,
                    path=path,
                    profile_version=10,
                )
                old_profile = json.loads(path.read_text(encoding="utf-8"))
                loaded = load_profile(validate_provider_base_url, path=path)
                upgraded_assignments = {
                    **loaded[1],
                    "KNOWLEDGE_REVIEW_MODEL": "secondary",
                }
                upgraded_grants = {
                    "pool-main": [
                        "book_knowledge",
                        "source_text",
                        "translation_text",
                    ],
                    "pool-secondary": [
                        "book_knowledge",
                        "source_text",
                    ],
                }
                replace_profile(
                    loaded[0],
                    upgraded_assignments,
                    loaded[2],
                    upgraded_grants,
                    loaded[4],
                    validate_provider_base_url,
                    embedding=loaded[5],
                    path=path,
                    profile_version=11,
                )
                upgraded = json.loads(path.read_text(encoding="utf-8"))

        self.assertEqual(old_profile["version"], 10)
        self.assertEqual(upgraded["version"], 11)
        self.assertEqual(
            upgraded["grants"]["pool-secondary"],
            ["book_knowledge", "source_text"],
        )
        self.assertEqual(
            {
                role: slot
                for role, slot in upgraded["assignments"].items()
                if role != "KNOWLEDGE_REVIEW_MODEL"
            },
            old_profile["assignments"],
        )

    def test_complex_proofread_role_saves_as_v13_with_explicit_overseas_binding(self):
        pool, assignments, fallback, _, keys, _ = (
            self._saved_api_assignment_settings()
        )
        assignments.update(
            {
                "REWORK_MODEL": "main",
                "KNOWLEDGE_REVIEW_MODEL": "main",
                "METADATA_TRANSLATION_MODEL": "main",
                "COMPLEX_PROOFREAD_MODEL": "secondary",
            }
        )
        pool["secondary"].update(
            {
                "model_origin_class": "overseas",
                "model_producer": "Synthetic overseas provider",
                "model_origin_evidence": "synthetic test fixture",
                "model_origin_verified_at": "2026-11-27",
            }
        )
        grants = {
            "pool-main": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ],
            "pool-secondary": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ],
        }
        vault = {}

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with (
                patch(
                    "api_pool_store.write_secret",
                    side_effect=lambda ref, value: vault.update({ref: value}),
                ),
                patch(
                    "api_pool_store.read_secret",
                    side_effect=lambda ref: vault[ref],
                ),
            ):
                save_profile(
                    pool,
                    assignments,
                    fallback,
                    grants,
                    keys,
                    validate_provider_base_url,
                    path=path,
                    profile_version=12,
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                loaded = load_profile(validate_provider_base_url, path=path)

        self.assertEqual(profile["version"], 13)
        self.assertEqual(
            loaded[1]["COMPLEX_PROOFREAD_MODEL"],
            "secondary",
        )

    def test_complex_proofread_profile_rejects_unqualified_or_shared_route(self):
        for invalid_case in (
            "unknown",
            "domestic",
            "shared_identity",
            "shared_endpoint",
            "shared_model",
            "final_same_route",
        ):
            with self.subTest(invalid_case=invalid_case):
                pool, assignments, fallback, _, keys, _ = (
                    self._saved_api_assignment_settings()
                )
                assignments.update(
                    {
                        "REWORK_MODEL": "main",
                        "KNOWLEDGE_REVIEW_MODEL": "main",
                        "METADATA_TRANSLATION_MODEL": "main",
                        "COMPLEX_PROOFREAD_MODEL": "secondary",
                    }
                )
                pool["secondary"].update(
                    {
                        "model_origin_class": (
                            "domestic"
                            if invalid_case == "domestic"
                            else (
                                "overseas"
                                if invalid_case
                                in {
                                    "shared_identity",
                                    "shared_endpoint",
                                    "shared_model",
                                    "final_same_route",
                                }
                                else "unknown"
                            )
                        ),
                        "model_producer": (
                            ""
                            if invalid_case == "unknown"
                            else "Synthetic provider"
                        ),
                        "model_origin_evidence": (
                            ""
                            if invalid_case == "unknown"
                            else "synthetic test fixture"
                        ),
                        "model_origin_verified_at": (
                            "" if invalid_case == "unknown" else "2026-11-27"
                        ),
                    }
                )
                if invalid_case == "shared_identity":
                    pool["secondary"]["base_url"] = pool["main"]["base_url"]
                    pool["secondary"]["model"] = pool["main"]["model"]
                elif invalid_case == "shared_endpoint":
                    pool["secondary"]["base_url"] = pool["main"]["base_url"]
                elif invalid_case == "shared_model":
                    pool["secondary"]["model"] = pool["main"]["model"]
                elif invalid_case == "final_same_route":
                    assignments["FINAL_REVIEW_MODEL"] = "secondary"
                grants = {
                    "pool-main": [
                        "book_knowledge",
                        "source_text",
                        "translation_text",
                    ],
                    "pool-secondary": [
                        "book_knowledge",
                        "source_text",
                        "translation_text",
                    ],
                }
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "api-pool.json"
                    with patch("api_pool_store.write_secret") as write_secret:
                        with self.assertRaises(ValueError):
                            save_profile(
                                pool,
                                assignments,
                                fallback,
                                grants,
                                keys,
                                validate_provider_base_url,
                                path=path,
                                profile_version=12,
                            )
                    write_secret.assert_not_called()
                    self.assertFalse(path.exists())

    def test_gemini_embedding_2_profile_rejects_invalid_dimensions_before_key_write(self):
        settings = self._saved_api_assignment_settings()
        for dimensions in (True, 127, 3073, "768"):
            with self.subTest(dimensions=dimensions):
                embedding = {
                    "provider": "gemini",
                    "protocol": "google-genai",
                    "model": "gemini-embedding-2",
                    "google_data_tier": "paid",
                    "output_dimensionality": dimensions,
                    "grants": ["source_text"],
                    "model_origin_class": "overseas",
                    "model_producer": "Synthetic Google",
                    "model_origin_evidence": "synthetic test fixture",
                    "model_origin_verified_at": "2026-11-25",
                    "api_key": "synthetic-embedding-key",
                }
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "api-pool.json"
                    with patch("api_pool_store.write_secret") as write_secret:
                        with self.assertRaisesRegex(
                            ValueError,
                            "输出维度必须",
                        ):
                            save_profile(
                                *settings[:5],
                                validate_provider_base_url,
                                embedding=embedding,
                                path=path,
                            )
                    write_secret.assert_not_called()
                    self.assertFalse(path.exists())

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

    def test_api_wizard_keyboard_interrupt_is_reported_as_cancellation(self):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch(
                    "scripts.configure_api_pool._persistent_profile_path",
                    return_value=Path(directory) / "api-pool.json",
                ),
                patch(
                    "scripts.configure_api_pool.configure",
                    side_effect=KeyboardInterrupt,
                ),
                patch("sys.stdout", output),
            ):
                result = configure_api_pool_main([])

        self.assertEqual(result, 130)
        self.assertIn("已取消", output.getvalue())

    def test_api_wizard_eof_remains_an_incomplete_configuration_error(self):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch(
                    "scripts.configure_api_pool._persistent_profile_path",
                    return_value=Path(directory) / "api-pool.json",
                ),
                patch(
                    "scripts.configure_api_pool.configure",
                    side_effect=EOFError,
                ),
                patch("sys.stdout", output),
            ):
                result = configure_api_pool_main([])

        self.assertEqual(result, 1)
        self.assertIn("输入结束", output.getvalue())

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
