import asyncio
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from knowledge_extraction_execution import (
    KnowledgeExtractionLedger,
    find_unresolved_synthesis_requests,
    lock_knowledge_review,
)


def _response(text, response_id="synthetic-response-1"):
    return SimpleNamespace(
        id=response_id,
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=text),
                finish_reason="stop",
            )
        ],
        usage=SimpleNamespace(prompt_tokens=12),
    )


def _validate(text, finish_reason, prompt_tokens):
    if finish_reason != "stop" or prompt_tokens != 12:
        raise ValueError("invalid synthetic response")
    return json.loads(text)


class KnowledgeExtractionExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "candidate-run"
        self.identity = {
            "source_snapshot_id": "synthetic-snapshot",
            "request_model": "synthetic-model",
            "tokenizer_sha256": "a" * 64,
        }
        self.payload = {
            "messages": [
                {"role": "system", "content": "synthetic system"},
                {"role": "user", "content": "synthetic source"},
            ],
            "max_tokens": 10,
        }

    def _execute(self, ledger, provider_call, pre_request_check=None):
        return ledger.execute(
            "extract-B0001",
            phase="extraction",
            model_id="synthetic-model",
            request_payload=self.payload,
            provider_call=provider_call,
            validate_response=_validate,
            pre_request_check=pre_request_check,
        )

    def test_validated_checkpoint_is_reused_without_provider_call(self):
        first = KnowledgeExtractionLedger(self.root, self.identity)
        first_result, first_meta = asyncio.run(
            self._execute(
                first,
                lambda: asyncio.sleep(0, result=_response('{"ok":true}')),
            )
        )
        self.assertEqual(first_result, {"ok": True})
        self.assertFalse(first_meta["reused"])

        checkpoint_path = self.root / "extract-B0001.checkpoint.json"
        legacy_checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        legacy_checkpoint.pop("provider_response_id")
        checkpoint_path.write_text(
            json.dumps(legacy_checkpoint),
            encoding="utf-8",
        )

        second = KnowledgeExtractionLedger(self.root, self.identity)
        provider_call = AsyncMock()
        second_result, second_meta = asyncio.run(
            self._execute(second, provider_call)
        )
        self.assertEqual(second_result, first_result)
        self.assertTrue(second_meta["reused"])
        provider_call.assert_not_awaited()

    def test_new_synthesis_retry_can_adopt_exact_legacy_prompt_identity(self):
        legacy_identity = {
            **self.identity,
            "system_prompt_sha256": "a" * 64,
        }
        legacy = KnowledgeExtractionLedger(self.root, legacy_identity)
        asyncio.run(
            self._execute(
                legacy,
                lambda: asyncio.sleep(0, result=_response('{"ok":true}')),
            )
        )
        run_record_bytes = (self.root / "run.json").read_bytes()

        current = KnowledgeExtractionLedger(
            self.root,
            {**self.identity, "system_prompt_sha256": "b" * 64},
        )
        self.assertTrue(
            current.adopt_legacy_system_prompt_identity_for_new_retry(
                "a" * 64
            )
        )
        current.validate_output_directory(())
        self.assertEqual(current.run_id, legacy.run_id)
        self.assertEqual((self.root / "run.json").read_bytes(), run_record_bytes)

    def test_legacy_retry_identity_does_not_adopt_other_identity_changes(self):
        legacy_identity = {
            **self.identity,
            "system_prompt_sha256": "a" * 64,
        }
        legacy = KnowledgeExtractionLedger(self.root, legacy_identity)
        asyncio.run(
            self._execute(
                legacy,
                lambda: asyncio.sleep(0, result=_response('{"ok":true}')),
            )
        )
        current = KnowledgeExtractionLedger(
            self.root,
            {
                **self.identity,
                "provider_id": "different-provider",
                "system_prompt_sha256": "b" * 64,
            },
        )
        self.assertFalse(
            current.adopt_legacy_system_prompt_identity_for_new_retry(
                "a" * 64
            )
        )

    def test_invalid_response_is_checkpointed_and_revalidated_without_resend(self):
        ledger = KnowledgeExtractionLedger(self.root, self.identity)
        invalid_response = "not valid synthetic JSON"

        with self.assertRaises(json.JSONDecodeError):
            asyncio.run(
                self._execute(
                    ledger,
                    lambda: asyncio.sleep(0, result=_response(invalid_response)),
                )
            )

        checkpoint_path = self.root / "extract-B0001.checkpoint.json"
        checkpoint_text = checkpoint_path.read_text(encoding="utf-8")
        checkpoint = json.loads(checkpoint_text)
        self.assertEqual(checkpoint["response_text"], invalid_response)
        self.assertEqual(
            checkpoint["response_sha256"],
            hashlib.sha256(invalid_response.encode("utf-8")).hexdigest(),
        )
        self.assertEqual(
            checkpoint["provider_response_id"],
            "synthetic-response-1",
        )
        failure = json.loads(
            (self.root / "extract-B0001.failure.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(failure["status"], "response_checkpointed")

        retry = KnowledgeExtractionLedger(self.root, self.identity)
        provider_call = AsyncMock()
        with self.assertRaises(json.JSONDecodeError):
            asyncio.run(self._execute(retry, provider_call))
        provider_call.assert_not_awaited()

        failure_text = (
            self.root / "extract-B0001.failure.json"
        ).read_text(encoding="utf-8")
        self.assertNotIn(invalid_response, failure_text)

    def test_invalid_provider_response_id_is_not_persisted(self):
        ledger = KnowledgeExtractionLedger(self.root, self.identity)
        asyncio.run(
            self._execute(
                ledger,
                lambda: asyncio.sleep(
                    0,
                    result=_response('{"ok":true}', "response id with spaces"),
                ),
            )
        )

        checkpoint = json.loads(
            (self.root / "extract-B0001.checkpoint.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertNotIn("provider_response_id", checkpoint)

    def test_unknown_provider_result_is_never_resent(self):
        first = KnowledgeExtractionLedger(self.root, self.identity)

        async def lost_response():
            raise TimeoutError("sensitive source and credential marker")

        with self.assertRaisesRegex(TimeoutError, "sensitive source"):
            asyncio.run(self._execute(first, lost_response))

        failure_path = self.root / "extract-B0001.failure.json"
        failure_text = failure_path.read_text(encoding="utf-8")
        failure = json.loads(failure_text)
        self.assertEqual(failure["status"], "sent_unknown")
        self.assertEqual(failure["error_type"], "TimeoutError")
        self.assertNotIn("sensitive source", failure_text)
        self.assertNotIn("credential marker", failure_text)
        self.assertNotIn("synthetic source", failure_text)

        retry = KnowledgeExtractionLedger(self.root, self.identity)
        retry.validate_output_directory(())
        provider_call = AsyncMock()
        with self.assertRaisesRegex(ValueError, "automatic resend is refused"):
            asyncio.run(self._execute(retry, provider_call))
        provider_call.assert_not_awaited()

    def test_explicit_synthesis_retry_has_new_linked_request_and_reuses_checkpoint(self):
        ledger = KnowledgeExtractionLedger(self.root, self.identity)
        base_request_id = "synthesis-R001B0001"

        async def lost_response():
            raise TimeoutError("synthetic timeout")

        with self.assertRaises(TimeoutError):
            asyncio.run(
                ledger.execute(
                    base_request_id,
                    phase="synthesis",
                    model_id="synthetic-model",
                    request_payload=self.payload,
                    provider_call=lost_response,
                    validate_response=_validate,
                )
            )

        self.assertEqual(
            find_unresolved_synthesis_requests(self.root),
            [{"request_id": base_request_id, "status": "sent_unknown"}],
        )
        retry = KnowledgeExtractionLedger(self.root, self.identity)
        retry_request_id, supersedes_request_id = retry.next_synthesis_attempt(
            base_request_id
        )
        self.assertEqual(
            retry_request_id,
            "synthesis-R001B0001-retry-0001",
        )
        self.assertEqual(supersedes_request_id, base_request_id)
        result, metadata = asyncio.run(
            retry.execute(
                retry_request_id,
                phase="synthesis",
                model_id="synthetic-model",
                request_payload=self.payload,
                provider_call=lambda: asyncio.sleep(
                    0,
                    result=_response('{"ok":true}', "synthetic-retry-response"),
                ),
                validate_response=_validate,
                supersedes_request_id=supersedes_request_id,
                request_timeout_seconds=600.0,
            )
        )
        self.assertEqual(result, {"ok": True})
        self.assertFalse(metadata["reused"])
        self.assertEqual(retry.request_intent_count(), 2)

        retry_intent = json.loads(
            (
                self.root
                / "synthesis-R001B0001-retry-0001.intent.json"
            ).read_text(encoding="utf-8")
        )
        retry_checkpoint = json.loads(
            (
                self.root
                / "synthesis-R001B0001-retry-0001.checkpoint.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(retry_intent["supersedes_request_id"], base_request_id)
        self.assertEqual(retry_intent["request_timeout_seconds"], 600.0)
        self.assertEqual(
            retry_checkpoint["supersedes_request_id"],
            base_request_id,
        )
        self.assertEqual(retry_checkpoint["request_timeout_seconds"], 600.0)
        self.assertEqual(find_unresolved_synthesis_requests(self.root), [])

        provider_call = AsyncMock()
        reused_request_id, reused_parent_id = retry.next_synthesis_attempt(
            base_request_id
        )
        self.assertEqual(reused_request_id, retry_request_id)
        self.assertEqual(reused_parent_id, base_request_id)
        reused_result, reused_metadata = asyncio.run(
            retry.execute(
                reused_request_id,
                phase="synthesis",
                model_id="synthetic-model",
                request_payload=self.payload,
                provider_call=provider_call,
                validate_response=_validate,
                supersedes_request_id=reused_parent_id,
                request_timeout_seconds=600.0,
            )
        )
        self.assertEqual(reused_result, {"ok": True})
        self.assertTrue(reused_metadata["reused"])
        provider_call.assert_not_awaited()

    def test_request_timeout_must_be_finite_and_positive(self):
        ledger = KnowledgeExtractionLedger(self.root, self.identity)
        provider_call = AsyncMock()
        for timeout in (True, 0, -1, float("nan"), float("inf"), "600"):
            with self.subTest(timeout=timeout):
                with self.assertRaisesRegex(ValueError, "timeout is invalid"):
                    asyncio.run(
                        ledger.execute(
                            "extract-B0001",
                            phase="extraction",
                            model_id="synthetic-model",
                            request_payload=self.payload,
                            provider_call=provider_call,
                            validate_response=_validate,
                            request_timeout_seconds=timeout,
                        )
                    )
        provider_call.assert_not_awaited()
        self.assertEqual(list(self.root.glob("*.intent.json")), [])

    def test_synthesis_retry_cannot_supersede_a_checkpointed_request(self):
        ledger = KnowledgeExtractionLedger(self.root, self.identity)
        base_request_id = "synthesis-R001B0001"
        asyncio.run(
            ledger.execute(
                base_request_id,
                phase="synthesis",
                model_id="synthetic-model",
                request_payload=self.payload,
                provider_call=lambda: asyncio.sleep(
                    0,
                    result=_response('{"ok":true}'),
                ),
                validate_response=_validate,
            )
        )
        self.assertEqual(
            ledger.next_synthesis_attempt(base_request_id),
            (base_request_id, None),
        )
        provider_call = AsyncMock()
        with self.assertRaisesRegex(ValueError, "not an explicitly retryable checkpoint"):
            asyncio.run(
                ledger.execute(
                    f"{base_request_id}-retry-0001",
                    phase="synthesis",
                    model_id="synthetic-model",
                    request_payload=self.payload,
                    provider_call=provider_call,
                    validate_response=_validate,
                    supersedes_request_id=base_request_id,
                )
            )
        provider_call.assert_not_awaited()

    def test_checkpointed_validation_failure_requires_explicit_linked_retry(self):
        ledger = KnowledgeExtractionLedger(self.root, self.identity)
        base_request_id = "synthesis-R001B0001"

        def reject_response(text, finish_reason, prompt_tokens):
            raise ValueError("synthetic validation failure")

        with self.assertRaisesRegex(ValueError, "synthetic validation failure"):
            asyncio.run(
                ledger.execute(
                    base_request_id,
                    phase="synthesis",
                    model_id="synthetic-model",
                    request_payload=self.payload,
                    provider_call=lambda: asyncio.sleep(
                        0,
                        result=_response('{"ok":true}'),
                    ),
                    validate_response=reject_response,
                )
            )

        self.assertEqual(
            find_unresolved_synthesis_requests(self.root),
            [
                {
                    "request_id": base_request_id,
                    "status": "response_checkpointed",
                }
            ],
        )
        with self.assertRaisesRegex(ValueError, "explicit retry"):
            ledger.next_synthesis_attempt(base_request_id)

        retry = KnowledgeExtractionLedger(self.root, self.identity)
        retry_request_id, parent_request_id = retry.next_synthesis_attempt(
            base_request_id,
            retry_checkpointed_failure=True,
        )
        self.assertEqual(
            retry_request_id,
            "synthesis-R001B0001-retry-0001",
        )
        self.assertEqual(parent_request_id, base_request_id)
        retry_provider = AsyncMock(
            return_value=_response('{"ok":true}', "synthetic-retry-response")
        )
        with self.assertRaisesRegex(ValueError, "explicitly retryable checkpoint"):
            asyncio.run(
                retry.execute(
                    retry_request_id,
                    phase="synthesis",
                    model_id="synthetic-model",
                    request_payload=self.payload,
                    provider_call=retry_provider,
                    validate_response=_validate,
                    supersedes_request_id=parent_request_id,
                )
            )
        retry_provider.assert_not_awaited()
        self.assertFalse(
            (self.root / f"{retry_request_id}.intent.json").exists()
        )

        parent_checkpoint_path = (
            self.root / f"{base_request_id}.checkpoint.json"
        )
        original_checkpoint = parent_checkpoint_path.read_bytes()
        result, metadata = asyncio.run(
            retry.execute(
                retry_request_id,
                phase="synthesis",
                model_id="synthetic-model",
                request_payload=self.payload,
                provider_call=retry_provider,
                validate_response=_validate,
                supersedes_request_id=parent_request_id,
                request_timeout_seconds=600.0,
                allow_checkpointed_parent=True,
            )
        )
        self.assertEqual(result, {"ok": True})
        self.assertFalse(metadata["reused"])
        retry_provider.assert_awaited_once()
        self.assertEqual(parent_checkpoint_path.read_bytes(), original_checkpoint)
        retry_intent = json.loads(
            (self.root / f"{retry_request_id}.intent.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            retry_intent["supersedes_request_id"],
            base_request_id,
        )
        self.assertEqual(find_unresolved_synthesis_requests(self.root), [])

    def test_checkpoint_only_revalidation_reuses_same_response_without_provider(self):
        ledger = KnowledgeExtractionLedger(self.root, self.identity)
        request_id = "synthesis-R001B0001"

        def reject_response(text, finish_reason, prompt_tokens):
            raise ValueError("synthetic validation failure")

        with self.assertRaisesRegex(ValueError, "synthetic validation failure"):
            asyncio.run(
                ledger.execute(
                    request_id,
                    phase="synthesis",
                    model_id="synthetic-model",
                    request_payload=self.payload,
                    provider_call=lambda: asyncio.sleep(
                        0,
                        result=_response('{"ok":true}'),
                    ),
                    validate_response=reject_response,
                )
            )

        original_checkpoint = (
            self.root / f"{request_id}.checkpoint.json"
        ).read_bytes()
        revalidator = KnowledgeExtractionLedger(self.root, self.identity)
        selected_id, parent_id = revalidator.next_synthesis_attempt(
            request_id,
            revalidate_checkpointed_failure=True,
        )
        self.assertEqual((selected_id, parent_id), (request_id, None))
        provider_call = AsyncMock()
        result, metadata = asyncio.run(
            revalidator.execute(
                selected_id,
                phase="synthesis",
                model_id="synthetic-model",
                request_payload=self.payload,
                provider_call=provider_call,
                validate_response=_validate,
                checkpoint_only=True,
            )
        )
        provider_call.assert_not_awaited()
        self.assertEqual(result, {"ok": True})
        self.assertTrue(metadata["reused"])
        self.assertEqual(
            (self.root / f"{request_id}.checkpoint.json").read_bytes(),
            original_checkpoint,
        )
        revalidator.mark_checkpoint_revalidated(
            selected_id,
            response_sha256=metadata["response_sha256"],
            restored_glossary_candidate_ids=["B0001-glossary-0001"],
        )
        self.assertEqual(
            revalidator.next_synthesis_attempt(
                request_id,
                retry_checkpointed_failure=True,
            ),
            (request_id, None),
        )
        self.assertEqual(
            revalidator.next_synthesis_attempt(request_id),
            (f"{request_id}-retry-0001", request_id),
        )
        self.assertEqual(
            find_unresolved_synthesis_requests(self.root),
            [
                {
                    "request_id": request_id,
                    "status": "checkpoint_revalidated",
                }
            ],
        )
        self.assertTrue(
            (self.root / f"{request_id}.failure.json").is_file()
        )
        self.assertTrue(
            (self.root / f"{request_id}.revalidation.json").is_file()
        )
        artifact_bytes = {
            "Glossary_draft.json": b"{}",
            "STORY_SUMMARY_draft.md": b"# Draft\n",
            "KNOWLEDGE_PROVENANCE_draft.json": b"{}",
        }
        for name, content in artifact_bytes.items():
            (self.root / name).write_bytes(content)
        revalidator.mark_complete(
            {
                name: hashlib.sha256(content).hexdigest()
                for name, content in artifact_bytes.items()
            }
        )
        self.assertEqual(find_unresolved_synthesis_requests(self.root), [])
        (self.root / "Glossary_draft.json").write_bytes(b'{"changed":true}')
        with self.assertRaisesRegex(ValueError, "artifact digest"):
            find_unresolved_synthesis_requests(self.root)

    def test_checkpoint_only_revalidation_follows_existing_retry_chain(self):
        base_request_id = "synthesis-R001B0001"
        base = KnowledgeExtractionLedger(self.root, self.identity)

        async def lost_response():
            raise TimeoutError("synthetic timeout")

        with self.assertRaises(TimeoutError):
            asyncio.run(
                base.execute(
                    base_request_id,
                    phase="synthesis",
                    model_id="synthetic-model",
                    request_payload=self.payload,
                    provider_call=lost_response,
                    validate_response=_validate,
                )
            )

        retry = KnowledgeExtractionLedger(self.root, self.identity)
        retry_request_id, supersedes_request_id = retry.next_synthesis_attempt(
            base_request_id,
            retry_checkpointed_failure=True,
        )
        self.assertEqual(
            (retry_request_id, supersedes_request_id),
            (f"{base_request_id}-retry-0001", base_request_id),
        )

        def reject_response(text, finish_reason, prompt_tokens):
            raise ValueError("synthetic checkpoint validation failure")

        with self.assertRaisesRegex(ValueError, "checkpoint validation failure"):
            asyncio.run(
                retry.execute(
                    retry_request_id,
                    phase="synthesis",
                    model_id="synthetic-model",
                    request_payload=self.payload,
                    provider_call=lambda: asyncio.sleep(
                        0,
                        result=_response("not valid synthetic JSON"),
                    ),
                    validate_response=reject_response,
                    supersedes_request_id=supersedes_request_id,
                )
            )

        revalidator = KnowledgeExtractionLedger(self.root, self.identity)
        selected_id, parent_id = revalidator.next_synthesis_attempt(
            base_request_id,
            revalidate_checkpointed_failure=True,
        )
        self.assertEqual(
            (selected_id, parent_id),
            (retry_request_id, base_request_id),
        )

    def test_checkpoint_only_execution_refuses_missing_checkpoint_without_intent(self):
        ledger = KnowledgeExtractionLedger(self.root, self.identity)
        request_id = "extract-B0001"
        provider_call = AsyncMock()
        with self.assertRaisesRegex(ValueError, "existing extraction run"):
            asyncio.run(
                ledger.execute(
                    request_id,
                    phase="extraction",
                    model_id="synthetic-model",
                    request_payload=self.payload,
                    provider_call=provider_call,
                    validate_response=_validate,
                    checkpoint_only=True,
                )
            )
        provider_call.assert_not_awaited()
        self.assertFalse((self.root / f"{request_id}.intent.json").exists())

    def test_http_failure_diagnostic_records_status_without_error_body(self):
        ledger = KnowledgeExtractionLedger(self.root, self.identity)

        class SyntheticRateLimitError(Exception):
            status_code = 429

        async def rate_limited():
            raise SyntheticRateLimitError("provider body contains private source text")

        with self.assertRaisesRegex(SyntheticRateLimitError, "private source text"):
            asyncio.run(self._execute(ledger, rate_limited))

        failure_text = (
            self.root / "extract-B0001.failure.json"
        ).read_text(encoding="utf-8")
        failure = json.loads(failure_text)
        self.assertEqual(failure["http_status"], 429)
        self.assertEqual(failure["status"], "response_received_uncheckpointed")
        self.assertNotIn("private source text", failure_text)
        self.assertNotIn("synthetic source", failure_text)
        self.assertFalse((self.root / "extract-B0001.checkpoint.json").exists())

    def test_legacy_checkpoint_cannot_match_a_new_contract_payload(self):
        ledger = KnowledgeExtractionLedger(self.root, self.identity)
        asyncio.run(
            ledger.execute(
                "synthesis-R001B0001-retry-0006",
                phase="synthesis",
                model_id="synthetic-model",
                request_payload=self.payload,
                provider_call=lambda: asyncio.sleep(
                    0, result=_response('{"ok":true}')
                ),
                validate_response=_validate,
            )
        )
        updated_payload = {
            **self.payload,
            "synthesis_evidence_contract_version": 2,
            "synthesis_prompt_version": "candidate-lineage-v2",
        }
        provider_call = AsyncMock()

        with self.assertRaisesRegex(ValueError, "checkpoint does not match"):
            asyncio.run(
                ledger.execute(
                    "synthesis-R001B0001-retry-0006",
                    phase="synthesis",
                    model_id="synthetic-model",
                    request_payload=updated_payload,
                    provider_call=provider_call,
                    validate_response=_validate,
                )
            )

        provider_call.assert_not_awaited()

    def test_pre_request_check_failure_creates_no_sent_unknown_intent(self):
        ledger = KnowledgeExtractionLedger(self.root, self.identity)
        provider_call = AsyncMock()

        def reject_changed_capability():
            raise ValueError("synthetic capability mismatch")

        with self.assertRaisesRegex(ValueError, "capability mismatch"):
            asyncio.run(
                self._execute(
                    ledger,
                    provider_call,
                    pre_request_check=reject_changed_capability,
                )
            )

        provider_call.assert_not_awaited()
        self.assertEqual(list(self.root.glob("*.intent.json")), [])

    def test_request_lock_rejects_a_concurrent_identical_run(self):
        async def scenario():
            first = KnowledgeExtractionLedger(self.root, self.identity)
            started = asyncio.Event()
            release = asyncio.Event()

            async def slow_provider():
                started.set()
                await release.wait()
                return _response('{"ok":true}')

            first_task = asyncio.create_task(self._execute(first, slow_provider))
            await started.wait()
            try:
                concurrent = KnowledgeExtractionLedger(self.root, self.identity)
                with self.assertRaisesRegex(ValueError, "request is active"):
                    await self._execute(
                        concurrent,
                        lambda: asyncio.sleep(0, result=_response('{"ok":false}')),
                    )
            finally:
                release.set()
            await first_task

        asyncio.run(scenario())

    def test_knowledge_review_lock_rejects_an_identical_active_run(self):
        run_id = "b" * 64
        self.root.mkdir(parents=True)
        with lock_knowledge_review(self.root, run_id):
            with self.assertRaisesRegex(ValueError, "review run is active"):
                with lock_knowledge_review(self.root, run_id):
                    pass


if __name__ == "__main__":
    unittest.main()
