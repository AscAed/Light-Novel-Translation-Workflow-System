import asyncio
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from knowledge_extraction_execution import KnowledgeExtractionLedger
from scripts.diagnose_synthesis_checkpoint import (
    diagnose_synthesis_checkpoint,
)


class DiagnoseSynthesisCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "candidate-run"
        self.identity = {
            "source_snapshot_id": "synthetic-snapshot",
            "request_model": "synthetic-model",
            "tokenizer_sha256": "a" * 64,
        }
        self.request_id = "synthesis-R001B0001"
        self.response_text = '{"private":"synthetic manuscript-derived output"}'
        self.ledger = KnowledgeExtractionLedger(self.root, self.identity)
        self.request_payload = {
            "synthesis_evidence_contract_version": 2,
            "synthesis_prompt_version": "candidate-lineage-v2",
            "synthesis_batch_policy_version": "candidate-cap-v1",
            "synthesis_max_candidates_per_batch": 16,
            "messages": [
                {"role": "system", "content": "synthetic synthesis contract"},
                {"role": "user", "content": "synthetic candidate input"},
            ],
            "response_format": {"type": "json_object"},
        }

    def _write_failed_checkpoint(
        self,
        *,
        finish_reason="length",
        supersedes_request_id=None,
    ):
        async def provider_call():
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content=self.response_text),
                        finish_reason=finish_reason,
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=42),
            )

        def validate_response(_text, reason, _prompt_tokens):
            if reason != "stop":
                raise ValueError("synthetic response rejected")
            return {}

        with self.assertRaisesRegex(ValueError, "synthetic response rejected"):
            asyncio.run(
                self.ledger.execute(
                    self.request_id,
                    phase="synthesis",
                    model_id="synthetic-model",
                    request_payload=self.request_payload,
                    provider_call=provider_call,
                    validate_response=validate_response,
                    supersedes_request_id=supersedes_request_id,
                )
            )

    def test_diagnoses_truncated_checkpoint_without_returning_response_text(self):
        self._write_failed_checkpoint()

        report = diagnose_synthesis_checkpoint(self.root, self.request_id)

        self.assertEqual(report["checkpoint_integrity"], "verified")
        self.assertEqual(report["retry_lineage_status"], "validated")
        self.assertEqual(
            report["request_sha256_status"],
            "cross_file_consistent_payload_not_recomputed",
        )
        self.assertFalse(report["request_sha256_recomputed"])
        self.assertEqual(
            report["checkpoint_integrity_scope"],
            "run_retry_response_and_request_digest_cross_file_bindings",
        )
        self.assertEqual(report["response_disposition"], "rejected_incomplete")
        self.assertEqual(report["failure_status"], "response_checkpointed")
        self.assertEqual(
            report["contract_version"],
            2,
        )
        self.assertEqual(report["prompt_version"], "candidate-lineage-v2")
        self.assertEqual(
            report["synthesis_batch_policy_version"],
            "candidate-cap-v1",
        )
        self.assertEqual(report["synthesis_max_candidates_per_batch"], 16)
        self.assertEqual(report["batch_policy_metadata_status"], "recorded")
        self.assertEqual(
            report["response_sha256"],
            hashlib.sha256(self.response_text.encode("utf-8")).hexdigest(),
        )
        self.assertFalse(report["release_eligible"])
        self.assertEqual(report["provider_calls_during_diagnosis"], 0)
        self.assertNotIn("response_text", report)
        self.assertNotIn(self.response_text, repr(report))

    def test_rejects_checkpoint_response_hash_mismatch(self):
        self._write_failed_checkpoint()
        checkpoint_path = (
            self.root / f"{self.request_id}.checkpoint.json"
        )
        checkpoint = json.loads(
            checkpoint_path.read_text(encoding="utf-8")
        )
        checkpoint["response_sha256"] = "0" * 64
        checkpoint_path.write_text(
            json.dumps(checkpoint),
            encoding="utf-8",
        )

        with self.assertRaisesRegex(ValueError, "lineage is invalid"):
            diagnose_synthesis_checkpoint(self.root, self.request_id)

    def test_validates_retry_ancestry_and_preserves_checkpoint_files(self):
        base_request_id = self.request_id

        async def lost_response():
            raise TimeoutError("synthetic timeout")

        with self.assertRaises(TimeoutError):
            asyncio.run(
                self.ledger.execute(
                    base_request_id,
                    phase="synthesis",
                    model_id="synthetic-model",
                    request_payload=self.request_payload,
                    provider_call=lost_response,
                    validate_response=lambda *_: {},
                )
            )

        retry_request_id, parent_request_id = (
            self.ledger.next_synthesis_attempt(
                base_request_id,
                retry_checkpointed_failure=True,
            )
        )
        self.assertEqual(
            (retry_request_id, parent_request_id),
            (
                "synthesis-R001B0001-retry-0001",
                base_request_id,
            ),
        )
        self.request_id = retry_request_id
        self._write_failed_checkpoint(
            supersedes_request_id=parent_request_id
        )

        before = {
            path.name: path.read_bytes()
            for path in self.root.glob("*.json")
        }
        report = diagnose_synthesis_checkpoint(self.root, self.request_id)
        after = {
            path.name: path.read_bytes()
            for path in self.root.glob("*.json")
        }

        self.assertEqual(report["retry_lineage_status"], "validated")
        self.assertEqual(before, after)

    def test_rejects_consistently_rewritten_retry_parent(self):
        base_request_id = self.request_id

        async def lost_response():
            raise TimeoutError("synthetic timeout")

        with self.assertRaises(TimeoutError):
            asyncio.run(
                self.ledger.execute(
                    base_request_id,
                    phase="synthesis",
                    model_id="synthetic-model",
                    request_payload=self.request_payload,
                    provider_call=lost_response,
                    validate_response=lambda *_: {},
                )
            )

        retry_request_id, _ = self.ledger.next_synthesis_attempt(
            base_request_id,
            retry_checkpointed_failure=True,
        )
        self.request_id = retry_request_id
        self._write_failed_checkpoint(
            supersedes_request_id=base_request_id
        )
        forged_parent = "synthesis-R001B0001-retry-0009"
        for suffix in ("intent", "checkpoint", "failure"):
            path = self.root / f"{retry_request_id}.{suffix}.json"
            record = json.loads(path.read_text(encoding="utf-8"))
            record["supersedes_request_id"] = forged_parent
            path.write_text(json.dumps(record), encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "attempt lineage is invalid"):
            diagnose_synthesis_checkpoint(self.root, retry_request_id)


if __name__ == "__main__":
    unittest.main()
