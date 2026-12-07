from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.recover_legacy_synthesis_checkpoint import (
    _load_candidate_run,
    _atomic_publish_recovered_draft,
    _parse_args,
    _recovered_draft_path,
    _review_directory,
    _select_legacy_synthesis_attempt,
)


class _FakeLedger:
    def __init__(self, latest_request_id, intents):
        self.latest_request_id = latest_request_id
        self.intents = intents

    def next_synthesis_attempt(
        self,
        request_id,
        *,
        revalidate_checkpointed_failure=False,
    ):
        if request_id != "synthesis-R001B0001":
            raise AssertionError("Unexpected synthesis base request.")
        if not revalidate_checkpointed_failure:
            raise AssertionError("Historical selection must validate checkpoints.")
        return self.latest_request_id, None

    def _load_json(self, filename):
        return self.intents.get(filename)


class RecoveredDraftPublicationTests(unittest.TestCase):
    def test_candidate_directory_reparse_point_is_rejected_before_resolution(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            target = parent / "candidate-target"
            target.mkdir()
            linked_candidate = parent / "candidate-link"
            try:
                linked_candidate.symlink_to(target, target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"Directory symlinks are unavailable: {exc}")

            with self.assertRaisesRegex(
                ValueError, "Candidate run directory must be a regular directory"
            ):
                _load_candidate_run(
                    linked_candidate,
                    parent / "tokenizer.json",
                    "synthesis-R001B0001-retry-0006",
                )

    def test_review_directory_uses_new_version_without_overwriting_legacy_package(self):
        request_id = "synthesis-R001B0001-retry-0006"
        candidate_root = Path("projects/book/Knowledge/Candidates/run")
        data = {
            "synthesis_request_id": request_id,
            "synthesis_request_sha256": "a" * 64,
            "candidate_root": candidate_root,
        }
        expected = candidate_root.parent / (
            "run-recovery-0006-aaaaaaaa-review-v3"
        )
        self.assertEqual(_review_directory(data), expected)

    def test_versioned_draft_names_stay_inside_the_recovery_directory(self):
        data = {
            "synthesis_request_id": "synthesis-R001B0001-retry-0006",
            "synthesis_request_sha256": "a" * 64,
            "candidate_root": Path("projects/book/Knowledge/Candidates/run"),
        }

        self.assertEqual(
            _recovered_draft_path(data, "RecoveredDraft-v4"),
            _review_directory(data) / "RecoveredDraft-v4",
        )
        for name in ("../outside", "nested/RecoveredDraft", "draft"):
            with self.subTest(name=name), self.assertRaisesRegex(
                ValueError, "output name"
            ):
                _recovered_draft_path(data, name)

    def test_versioned_receipt_and_output_options_are_parseable(self):
        args = _parse_args(
            [
                "--candidate-dir",
                "candidate-run",
                "--tokenizer-json",
                "tokenizer.json",
                "--request-id",
                "synthesis-R001B0001-retry-0006",
                "--apply-review",
                "--receipt",
                "recovery-review-v4.json",
                "--output-name",
                "RecoveredDraft-v4",
            ]
        )

        self.assertEqual(args.receipt, "recovery-review-v4.json")
        self.assertEqual(args.output_name, "RecoveredDraft-v4")

    def test_explicit_historical_retry_is_selectable_after_newer_retry(self):
        ledger = _FakeLedger(
            "synthesis-R001B0001-retry-0007",
            {
                "synthesis-R001B0001-retry-0006.intent.json": {
                    "request_id": "synthesis-R001B0001-retry-0006",
                    "supersedes_request_id": (
                        "synthesis-R001B0001-retry-0005"
                    ),
                }
            },
        )

        selected = _select_legacy_synthesis_attempt(
            ledger,
            "synthesis-R001B0001-retry-0006",
        )

        self.assertEqual(
            selected,
            (
                "synthesis-R001B0001-retry-0006",
                "synthesis-R001B0001-retry-0005",
            ),
        )

    def test_explicit_retry_outside_lineage_is_rejected(self):
        ledger = _FakeLedger(
            "synthesis-R001B0001-retry-0006",
            {
                "synthesis-R001B0001-retry-0007.intent.json": {
                    "request_id": "synthesis-R001B0001-retry-0007",
                    "supersedes_request_id": (
                        "synthesis-R001B0001-retry-0006"
                    ),
                }
            },
        )

        with self.assertRaisesRegex(ValueError, "outside the validated retry lineage"):
            _select_legacy_synthesis_attempt(
                ledger,
                "synthesis-R001B0001-retry-0007",
            )

    def test_explicit_retry_with_wrong_parent_is_rejected(self):
        ledger = _FakeLedger(
            "synthesis-R001B0001-retry-0006",
            {
                "synthesis-R001B0001-retry-0006.intent.json": {
                    "request_id": "synthesis-R001B0001-retry-0006",
                    "supersedes_request_id": "synthesis-R001B0001-retry-0004",
                }
            },
        )

        with self.assertRaisesRegex(ValueError, "invalid retry parent"):
            _select_legacy_synthesis_attempt(
                ledger,
                "synthesis-R001B0001-retry-0006",
            )

    def test_publish_moves_complete_staging_directory_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            staging = parent / ".recovered-draft-stage-test" / "RecoveredDraft"
            staging.parent.mkdir()
            staging.mkdir()
            (staging / "receipt.json").write_text("receipt", encoding="utf-8")
            (staging / "draft.json").write_text("draft", encoding="utf-8")
            target = parent / "RecoveredDraft"

            result = _atomic_publish_recovered_draft(staging, target)

            self.assertEqual(result, target)
            self.assertFalse(staging.exists())
            self.assertEqual(
                sorted(path.name for path in target.iterdir()),
                ["draft.json", "receipt.json"],
            )

    def test_existing_recovered_draft_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            staging = parent / ".recovered-draft-stage-test" / "RecoveredDraft"
            staging.parent.mkdir()
            staging.mkdir()
            (staging / "draft.json").write_text("new", encoding="utf-8")
            target = parent / "RecoveredDraft"
            target.mkdir()
            (target / "draft.json").write_text("existing", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                _atomic_publish_recovered_draft(staging, target)

            self.assertEqual(
                (target / "draft.json").read_text(encoding="utf-8"),
                "existing",
            )
            self.assertEqual(
                (staging / "draft.json").read_text(encoding="utf-8"),
                "new",
            )

    def test_staging_must_be_a_sibling_of_target(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            staging_parent = parent / "unrelated" / ".recovered-draft-stage-test"
            staging_parent.mkdir(parents=True)
            staging = staging_parent / "RecoveredDraft"
            staging.mkdir()
            target = parent / "RecoveredDraft"

            with self.assertRaisesRegex(ValueError, "staging directory"):
                _atomic_publish_recovered_draft(staging, target)

            self.assertTrue(staging.is_dir())
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
