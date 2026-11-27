import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from knowledge_extraction_execution import (
    KnowledgeExtractionLedger,
    lock_knowledge_review,
)


def _response(text):
    return SimpleNamespace(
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

        second = KnowledgeExtractionLedger(self.root, self.identity)
        provider_call = AsyncMock()
        second_result, second_meta = asyncio.run(
            self._execute(second, provider_call)
        )
        self.assertEqual(second_result, first_result)
        self.assertTrue(second_meta["reused"])
        provider_call.assert_not_awaited()

    def test_unknown_provider_result_is_never_resent(self):
        first = KnowledgeExtractionLedger(self.root, self.identity)

        async def lost_response():
            raise TimeoutError("synthetic response loss")

        with self.assertRaisesRegex(TimeoutError, "synthetic response loss"):
            asyncio.run(self._execute(first, lost_response))

        retry = KnowledgeExtractionLedger(self.root, self.identity)
        provider_call = AsyncMock()
        with self.assertRaisesRegex(ValueError, "automatic resend is refused"):
            asyncio.run(self._execute(retry, provider_call))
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
