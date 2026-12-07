import asyncio
import hashlib
import json
import tempfile
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import Mock, patch

import pipeline
from gemini_decision import TRANSLATION_RISK_POLICY_ID
from translation_decision_shadow import (
    TranslationDecisionShadowError,
    run_translation_decision_shadow,
)


def _context(root, *, source="synthetic source", translation="synthetic translation"):
    source_bytes = source.encode("utf-8")
    candidate_bytes = translation.encode("utf-8")
    return {
        "run_root": Path(root),
        "run": {"run_id": "run-01", "work_id": "work-01"},
        "episode": {
            "episode_id": "episode-01",
            "source_version_id": "source-version-01",
        },
        "source_bytes": source_bytes,
        "candidate_bytes": candidate_bytes,
        "candidate_relative_path": "Drafts/episode-01.md",
        "candidate_revision": 0,
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "candidate_sha256": hashlib.sha256(candidate_bytes).hexdigest(),
        "policy_sha256": "a" * 64,
    }


@asynccontextmanager
async def _unlocked(*_args, **_kwargs):
    yield


def _result(event, status="completed"):
    return {
        "request_sha256": event["request_sha256"],
        "policy_id": event["policy_id"],
        "input_sha256": event["input_sha256"],
        "request_count": 1,
        "status": status,
        "risk_checks": (
            {
                "semantic_distortion": {
                    "yes_probability": 0.1,
                    "confidence": 0.9,
                },
                "material_omission": {
                    "yes_probability": 0.2,
                    "confidence": 0.8,
                },
                "unsupported_addition": {
                    "yes_probability": 0.05,
                    "confidence": 0.95,
                },
            }
            if status == "completed"
            else None
        ),
        "latency_ms": 12.5,
        "provider_input_tokens": 42,
    }


def _successful_audit(*_args, request_intent_callback, **_kwargs):
    intent = {
        "request_sha256": "1" * 64,
        "policy_id": TRANSLATION_RISK_POLICY_ID,
        "google_data_tier": "paid",
        "input_sha256": "2" * 64,
    }
    previous = request_intent_callback("lookup", intent)
    if previous is not None:
        return previous
    request_intent_callback("prepare", intent)
    result = _result(intent)
    result["google_data_tier"] = intent["google_data_tier"]
    request_intent_callback("complete", result)
    return result


class TranslationDecisionShadowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name) / "run"
        self.root.mkdir()
        self.context = _context(self.root)
        self.context_loader = patch(
            "translation_decision_shadow._review_context",
            return_value=self.context,
        )
        self.context_loader.start()
        self.addCleanup(self.context_loader.stop)
        self.lock = patch(
            "translation_decision_shadow._lock_episode_workflow",
            new=_unlocked,
        )
        self.lock.start()
        self.addCleanup(self.lock.stop)

    def _config_patches(self):
        return (
            patch.object(
                pipeline.Config,
                "PROVIDER_DATA_POLICY",
                {"gemini-decision": {"source_text", "translation_text"}},
            ),
            patch.object(pipeline.Config, "API_TIMEOUT", 5),
        )

    async def test_preview_is_read_only_and_has_no_private_text(self):
        activated = Mock(return_value=True)
        with self._config_patches()[0], self._config_patches()[1]:
            result = await run_translation_decision_shadow(
                self.root,
                "episode-01",
                "review-policy.json",
                profile_activator=activated,
            )

        self.assertEqual(result["action"], "preview")
        self.assertEqual(result["publication_effect"], "none")
        self.assertTrue(result["advisory_only"])
        self.assertEqual(result["receiver"], "Google Gemini Decisions API / gemini-decision-1")
        self.assertNotIn("synthetic source", json.dumps(result))
        self.assertNotIn("synthetic translation", json.dumps(result))
        self.assertFalse((self.root / "AIReviews").exists())
        activated.assert_not_called()

    async def test_completed_shadow_is_reused_without_loading_profile(self):
        activated = Mock(return_value=True)
        send_inputs = iter(("SEND",))
        preview_lines = []
        with self._config_patches()[0], self._config_patches()[1]:
            result = await run_translation_decision_shadow(
                self.root,
                "episode-01",
                "review-policy.json",
                send=True,
                input_fn=lambda _: next(send_inputs),
                output_fn=preview_lines.append,
                profile_activator=activated,
                audit_function=_successful_audit,
            )

        report_path = Path(result["result_path"])
        content = report_path.read_text(encoding="utf-8")
        self.assertEqual(result["action"], "audited")
        self.assertEqual(result["status"], "completed")
        self.assertTrue(result["advisory_only"])
        self.assertEqual(result["publication_effect"], "none")
        self.assertEqual(len(preview_lines), 1)
        self.assertIn("source_sha256", preview_lines[0])
        self.assertIn("serialized_input_chars", preview_lines[0])
        self.assertNotIn("synthetic source", preview_lines[0])
        self.assertNotIn("synthetic translation", preview_lines[0])
        self.assertNotIn("synthetic source", content)
        self.assertNotIn("synthetic translation", content)
        self.assertEqual(activated.call_count, 1)
        with self._config_patches()[0], self._config_patches()[1]:
            reused = await run_translation_decision_shadow(
                self.root,
                "episode-01",
                "review-policy.json",
                send=True,
                input_fn=Mock(side_effect=AssertionError("must not prompt")),
                profile_activator=Mock(
                    side_effect=AssertionError("must not load credentials")
                ),
                audit_function=Mock(
                    side_effect=AssertionError("must not send")
                ),
            )

        self.assertEqual(reused["action"], "reused")
        self.assertEqual(reused["status"], "completed")

    async def test_completion_rejects_google_tier_mismatch(self):
        def mismatched_tier_audit(
            *_args,
            request_intent_callback,
            **_kwargs,
        ):
            intent = {
                "request_sha256": "1" * 64,
                "policy_id": TRANSLATION_RISK_POLICY_ID,
                "google_data_tier": "paid",
                "input_sha256": "2" * 64,
            }
            request_intent_callback("lookup", intent)
            request_intent_callback("prepare", intent)
            result = _result(intent)
            result["google_data_tier"] = "free_approved"
            request_intent_callback("complete", result)
            return result

        with self._config_patches()[0], self._config_patches()[1]:
            with self.assertRaisesRegex(
                TranslationDecisionShadowError,
                "data tier does not match",
            ):
                await run_translation_decision_shadow(
                    self.root,
                    "episode-01",
                    "review-policy.json",
                    send=True,
                    input_fn=lambda _: "SEND",
                    profile_activator=lambda: True,
                    audit_function=mismatched_tier_audit,
                )

        record_path = next(
            (
                self.root
                / "AIReviews"
                / "episode-01"
                / "DecisionShadow"
            ).glob("risk-*-attempt-*.json")
        )
        record = json.loads(record_path.read_text(encoding="utf-8"))
        self.assertEqual(record["status"], "sent_unknown")
        self.assertEqual(record["google_data_tier"], "paid")
        self.assertIsNone(record["result"])

    async def test_sent_unknown_blocks_retry_and_explicit_resolution_is_audited(self):
        def interrupted_audit(*_args, request_intent_callback, **_kwargs):
            intent = {
                "request_sha256": "1" * 64,
                "policy_id": TRANSLATION_RISK_POLICY_ID,
                "google_data_tier": "paid",
                "input_sha256": "2" * 64,
            }
            request_intent_callback("lookup", intent)
            request_intent_callback("prepare", intent)
            raise RuntimeError("synthetic interrupted after intent")

        with self._config_patches()[0], self._config_patches()[1]:
            with self.assertRaisesRegex(RuntimeError, "synthetic interrupted"):
                await run_translation_decision_shadow(
                    self.root,
                    "episode-01",
                    "review-policy.json",
                    send=True,
                    input_fn=lambda _: "SEND",
                    profile_activator=lambda: True,
                    audit_function=interrupted_audit,
                )

        activated = Mock(return_value=True)
        no_prompt = Mock(side_effect=AssertionError("retry must be blocked"))
        with self._config_patches()[0], self._config_patches()[1]:
            with self.assertRaisesRegex(
                TranslationDecisionShadowError,
                "sent_unknown",
            ):
                await run_translation_decision_shadow(
                    self.root,
                    "episode-01",
                    "review-policy.json",
                    send=True,
                    input_fn=no_prompt,
                    profile_activator=activated,
                )
        no_prompt.assert_not_called()
        activated.assert_not_called()

        inputs = iter(("SEND", "CONFIRM NOT SENT"))
        with self._config_patches()[0], self._config_patches()[1]:
            recovered = await run_translation_decision_shadow(
                self.root,
                "episode-01",
                "review-policy.json",
                send=True,
                resolve_unknown_not_sent=True,
                input_fn=lambda _: next(inputs),
                profile_activator=lambda: True,
                audit_function=_successful_audit,
            )

        records = sorted(
            (self.root / "AIReviews" / "episode-01" / "DecisionShadow").glob(
                "risk-*-attempt-*.json"
            )
        )
        self.assertEqual(recovered["action"], "audited")
        self.assertEqual(recovered["status"], "completed")
        self.assertEqual(len(records), 2)
        first = json.loads(records[0].read_text(encoding="utf-8"))
        second = json.loads(records[1].read_text(encoding="utf-8"))
        self.assertEqual(first["status"], "resolved_not_sent")
        self.assertEqual(first["resolution"]["action"], "confirmed_not_sent")
        self.assertEqual(second["attempt"], 2)

    async def test_source_change_after_send_confirmation_prevents_profile_load(self):
        changed = _context(self.root, source="changed source")
        self.context_loader.stop()
        loader = patch(
            "translation_decision_shadow._review_context",
            side_effect=(self.context, changed),
        )
        loader.start()
        self.addCleanup(loader.stop)
        activated = Mock(return_value=True)

        with self._config_patches()[0], self._config_patches()[1]:
            with self.assertRaisesRegex(
                TranslationDecisionShadowError,
                "changed after confirmation",
            ):
                await run_translation_decision_shadow(
                    self.root,
                    "episode-01",
                    "review-policy.json",
                    send=True,
                    input_fn=lambda _: "SEND",
                    profile_activator=activated,
                )
        activated.assert_not_called()
        self.assertFalse((self.root / "AIReviews").exists())

    async def test_oversized_serialized_input_is_rejected_before_profile_load(self):
        self.context_loader.stop()
        oversized = _context(self.root, source="s" * 12_000, translation="t" * 12_000)
        loader = patch(
            "translation_decision_shadow._review_context",
            return_value=oversized,
        )
        loader.start()
        self.addCleanup(loader.stop)
        activated = Mock(return_value=True)

        with self.assertRaisesRegex(ValueError, "no text was truncated or sent"):
            await run_translation_decision_shadow(
                self.root,
                "episode-01",
                "review-policy.json",
                send=True,
                input_fn=Mock(side_effect=AssertionError("must reject in preflight")),
                profile_activator=activated,
            )
        activated.assert_not_called()
        self.assertFalse((self.root / "AIReviews").exists())

    async def test_send_uses_saved_decision_runtime_without_loading_project_config(self):
        captured = {}

        def audit(*args, **kwargs):
            captured.update(kwargs)
            return _successful_audit(*args, **kwargs)

        with (
            patch.dict(
                "os.environ",
                {
                    "PROVIDER_DATA_POLICY": json.dumps(
                        {
                            "gemini-decision": [
                                "source_text",
                                "translation_text",
                            ]
                        }
                    ),
                    "API_TIMEOUT": "4.5",
                },
            ),
            patch.object(
                pipeline.Config,
                "load_config",
                side_effect=AssertionError("shadow must not load project config"),
            ),
        ):
            result = await run_translation_decision_shadow(
                self.root,
                "episode-01",
                "review-policy.json",
                send=True,
                input_fn=lambda _: "SEND",
                profile_activator=lambda: True,
                audit_function=audit,
            )

        self.assertEqual(result["action"], "audited")
        self.assertEqual(captured["api_timeout"], 4.5)
        self.assertEqual(
            captured["provider_data_policy"]["gemini-decision"],
            frozenset({"source_text", "translation_text"}),
        )


if __name__ == "__main__":
    unittest.main()
