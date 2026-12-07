import hashlib
import io
import json
import multiprocessing
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import review_translation_plan_content as content_review
from translation_plan_approval import write_new_json


def _try_review_write_lock(path, connection):
    try:
        with content_review._review_write_lock(Path(path)):
            connection.send("acquired")
    except ValueError:
        connection.send("locked")
    finally:
        connection.close()


class TranslationPlanContentReviewTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source_root = self.root / "SourceArchive"
        self.source_root.mkdir()
        self.plan_path = self.root / "plan.json"
        self.plan_path.write_text("{}", encoding="utf-8")
        self.template_path = self.root / "review-template.json"
        self.human_index_path = self.root / "SOURCE_MAP.json"
        self.human_index_path.write_text("{}", encoding="utf-8")
        self.working_path = self.root / "review-working.json"
        self.plan = {
            "source_root": str(self.source_root),
            "episodes": [
                {
                    "episode_id": "episode-1",
                    "position": 1,
                    "title": "Synthetic episode",
                    "source_input_file": "episodes/episode-1.md",
                    "translation_file": "episode-1.md",
                    "tm_key": "synthetic:episode-1",
                }
            ],
        }
        self.template = {
            "schema_version": 2,
            "review_scope": "full_content_review",
            "plan_sha256": "a" * 64,
            "work_id": "synthetic-work",
            "episode_count": 1,
            "ai_index_sha256": "b" * 64,
            "human_index_sha256": "c" * 64,
            "episodes": [
                {
                    "episode_id": "episode-1",
                    "position": 1,
                    "title": "Synthetic episode",
                    "source_version_id": "raw-version-1",
                    "source_input_file": "episodes/episode-1.md",
                    "source_sha256": "d" * 64,
                    "translation_file": "episode-1.md",
                    "tm_key": "synthetic:episode-1",
                    "human_relative_path": "episode-1.md",
                    "human_output_sha256": "e" * 64,
                    "mapping_decision": "pending",
                    "ai_edition_decision": "pending",
                    "human_edition_decision": "pending",
                    "issues": [],
                    "notes": "",
                }
            ],
        }
        write_new_json(self.template_path, self.template)
        self.patchers = [
            patch.object(
                content_review,
                "load_translation_plan",
                return_value=self.plan,
            ),
            patch.object(
                content_review,
                "create_plan_review_template",
                return_value=self.template,
            ),
            patch.object(
                content_review,
                "verify_plan_review_template",
                side_effect=self._verify_review,
            ),
            patch.object(
                content_review,
                "load_plan_review_context",
                return_value={},
            ),
            patch.object(
                content_review,
                "_read_verified_episode_texts",
                return_value=(
                    "Synthetic raw source.",
                    "Synthetic AI edition.",
                    "Synthetic human edition.",
                ),
            ),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def _verify_review(
        self,
        path,
        plan,
        human_index_path,
        *,
        require_complete=True,
    ):
        review_path = Path(path)
        review = json.loads(review_path.read_text(encoding="utf-8"))
        for field in (
            "schema_version",
            "review_scope",
            "plan_sha256",
            "work_id",
            "episode_count",
            "ai_index_sha256",
            "human_index_sha256",
        ):
            self.assertEqual(review[field], self.template[field])
        self.assertEqual(len(review["episodes"]), 1)
        episode = review["episodes"][0]
        expected_episode = self.template["episodes"][0]
        for field in (
            "episode_id",
            "position",
            "title",
            "source_version_id",
            "source_input_file",
            "source_sha256",
            "translation_file",
            "tm_key",
            "human_relative_path",
            "human_output_sha256",
        ):
            self.assertEqual(episode[field], expected_episode[field])
        for field in (
            "mapping_decision",
            "ai_edition_decision",
            "human_edition_decision",
        ):
            self.assertIn(episode[field], {"pending", "pass", "fail"})
        self.assertEqual(episode["issues"], [])
        self.assertIsInstance(episode["notes"], str)
        if any(
            episode[field] == "fail"
            for field in (
                "mapping_decision",
                "ai_edition_decision",
                "human_edition_decision",
            )
        ):
            self.assertTrue(episode["notes"])
        if require_complete:
            self.assertTrue(
                all(
                    episode[field] == "pass"
                    for field in (
                        "mapping_decision",
                        "ai_edition_decision",
                        "human_edition_decision",
                    )
                )
            )
        return review, hashlib.sha256(review_path.read_bytes()).hexdigest()

    def _run_review(self, answers, *, working_path=None):
        return content_review.review_translation_plan_content(
            plan_path=self.plan_path,
            template_path=self.template_path,
            human_index_path=self.human_index_path,
            working_review_path=working_path or self.working_path,
            input_fn=lambda _: next(answers),
            output=io.StringIO(),
        )

    def test_review_records_full_pass_decisions_and_binds_result_digest(self):
        result = self._run_review(iter(("p", "p", "p")))

        self.assertEqual(result["status"], "full_content_review_complete")
        self.assertEqual(result["decision_counts"], {
            "mapping_decision": 1,
            "ai_edition_decision": 1,
            "human_edition_decision": 1,
        })
        self.assertEqual(
            result["review_sha256"],
            hashlib.sha256(self.working_path.read_bytes()).hexdigest(),
        )
        self.assertFalse(result["approval_created"])
        self.assertEqual(result["provider_calls"], 0)
        self.assertEqual(result["network_requests"], 0)
        self.assertFalse(result["source_text_persisted"])

    def test_pause_and_resume_preserve_each_saved_decision(self):
        paused = self._run_review(iter(("p", "q")))
        saved, _ = self._verify_review(
            self.working_path,
            self.plan,
            self.human_index_path,
            require_complete=False,
        )
        self.assertEqual(paused["status"], "review_incomplete")
        self.assertEqual(saved["episodes"][0]["mapping_decision"], "pass")
        self.assertEqual(saved["episodes"][0]["ai_edition_decision"], "pending")

        resumed = self._run_review(iter(("k", "p", "p")))

        self.assertEqual(resumed["status"], "full_content_review_complete")
        completed, _ = self._verify_review(
            self.working_path,
            self.plan,
            self.human_index_path,
        )
        self.assertEqual(completed["episodes"][0]["mapping_decision"], "pass")

    def test_failed_decision_requires_and_persists_a_note(self):
        result = self._run_review(iter(("f", "mapping mismatch", "p", "p")))

        self.assertEqual(result["status"], "review_incomplete")
        review, _ = self._verify_review(
            self.working_path,
            self.plan,
            self.human_index_path,
            require_complete=False,
        )
        self.assertEqual(
            review["episodes"][0]["mapping_decision"],
            "fail",
        )
        self.assertEqual(
            review["episodes"][0]["notes"],
            "mapping mismatch",
        )

    def test_review_write_lock_rejects_a_concurrent_process(self):
        context = multiprocessing.get_context("spawn")
        parent_connection, child_connection = context.Pipe(duplex=False)
        process = context.Process(
            target=_try_review_write_lock,
            args=(str(self.template_path), child_connection),
        )
        with content_review._review_write_lock(self.template_path):
            process.start()
            child_connection.close()
            try:
                self.assertTrue(parent_connection.poll(15))
                self.assertEqual(parent_connection.recv(), "locked")
            finally:
                process.join(15)
                if process.is_alive():
                    process.terminate()
                    process.join()
                parent_connection.close()
        self.assertEqual(process.exitcode, 0)

    def test_invalid_failure_note_is_rejected_before_persisting_decision(self):
        with self.assertRaisesRegex(ValueError, "failure note is invalid"):
            self._run_review(iter(("f", "x" * 4097)))

        review, _ = self._verify_review(
            self.working_path,
            self.plan,
            self.human_index_path,
            require_complete=False,
        )
        self.assertEqual(
            review["episodes"][0]["mapping_decision"],
            "pending",
        )
        self.assertEqual(review["episodes"][0]["notes"], "")

    def test_working_review_cannot_overwrite_template_or_source_archive(self):
        with self.assertRaisesRegex(ValueError, "must not overwrite"):
            self._run_review(iter(()), working_path=self.template_path)

        archive_review = self.source_root / "review.json"
        with self.assertRaisesRegex(ValueError, "outside SourceArchive"):
            self._run_review(iter(()), working_path=archive_review)

        self.assertFalse(archive_review.exists())

    def test_working_review_rejects_reparse_point_before_resolving(self):
        linked_path = self.root / "review-link.json"
        try:
            linked_path.symlink_to(self.template_path)
        except OSError as exc:
            self.skipTest(f"Symlink creation is unavailable: {exc}")

        with self.assertRaisesRegex(ValueError, "must not be a link"):
            self._run_review(iter(()), working_path=linked_path)

        self.assertTrue(linked_path.is_symlink())

    def test_eof_exits_as_interrupted_without_traceback(self):
        output = io.StringIO()
        with patch.object(
            content_review,
            "review_translation_plan_content",
            side_effect=EOFError,
        ):
            with redirect_stdout(output):
                result = content_review.main(
                    [
                        "--plan",
                        str(self.plan_path),
                        "--template",
                        str(self.template_path),
                        "--human-index",
                        str(self.human_index_path),
                        "--working-review",
                        str(self.working_path),
                    ]
                )

        self.assertEqual(result, 130)
        self.assertIn("Review paused", output.getvalue())
        self.assertNotIn("Traceback", output.getvalue())


if __name__ == "__main__":
    unittest.main()
