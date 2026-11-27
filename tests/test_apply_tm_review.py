import io
import unittest
from unittest.mock import patch

from scripts import apply_tm_review


class ApplyTmReviewCliTests(unittest.TestCase):
    def test_ai_edition_map_is_verified_and_passed_to_template_and_publish(self):
        source_map = {
            "episode.md": {
                "source_version_id": "source-v1",
                "source_input_file": "episode.txt",
                "source_sha256": "a" * 64,
            }
        }
        common = [
            "--tm",
            "translation_memory.json",
            "--source-root",
            "SourceArchive",
            "--translation-root",
            "Translations",
            "--manifest",
            "source_manifest.json",
            "--ai-root",
            "RAWs_AI",
            "--edition-manifest",
            "source_editions_manifest.json",
            "--ai-index",
            "catalog.json",
        ]
        template_result = {
            "output": "review.json",
            "decision_count": 1,
            "output_sha256": "b" * 64,
        }
        publish_result = {
            "output": "translation_memory.reviewed.json",
            "decision_count": 1,
            "approved_pair_count": 1,
            "output_sha256": "c" * 64,
        }
        output = io.StringIO()

        with (
            patch.object(
                apply_tm_review,
                "_source_input_map_from_ai_index",
                return_value=source_map,
            ) as verify_index,
            patch.object(
                apply_tm_review,
                "create_tm_review_template",
                return_value=template_result,
            ) as create_template,
            patch.object(
                apply_tm_review,
                "publish_reviewed_tm",
                return_value=publish_result,
            ) as publish_reviewed,
        ):
            self.assertEqual(
                apply_tm_review.main(
                    [*common, "--create-template", "review.json"]
                ),
                0,
            )
            self.assertEqual(
                apply_tm_review.main(
                    [
                        *common,
                        "--review",
                        "review.json",
                        "--output",
                        "translation_memory.reviewed.json",
                    ]
                ),
                0,
            )

        self.assertEqual(verify_index.call_count, 2)
        verify_index.assert_called_with(
            source_root="SourceArchive",
            ai_root="RAWs_AI",
            manifest_relative_path="source_manifest.json",
            edition_manifest_relative_path="source_editions_manifest.json",
            index_relative_path="catalog.json",
        )
        self.assertEqual(create_template.call_args.kwargs["source_input_map"], source_map)
        self.assertEqual(create_template.call_args.kwargs["source_input_root"], "RAWs_AI")
        self.assertEqual(publish_reviewed.call_args.kwargs["source_input_map"], source_map)
        self.assertEqual(publish_reviewed.call_args.kwargs["source_input_root"], "RAWs_AI")

    def test_without_ai_root_keeps_archive_source_validation_mode(self):
        result = {
            "output": "review.json",
            "decision_count": 0,
            "output_sha256": "b" * 64,
        }
        with (
            patch.object(
                apply_tm_review,
                "_source_input_map_from_ai_index",
            ) as verify_index,
            patch.object(
                apply_tm_review,
                "create_tm_review_template",
                return_value=result,
            ) as create_template,
        ):
            self.assertEqual(
                apply_tm_review.main(
                    [
                        "--tm",
                        "translation_memory.json",
                        "--source-root",
                        "SourceArchive",
                        "--translation-root",
                        "Translations",
                        "--manifest",
                        "source_manifest.json",
                        "--create-template",
                        "review.json",
                    ]
                ),
                0,
            )

        verify_index.assert_not_called()
        self.assertIsNone(create_template.call_args.kwargs["source_input_root"])
        self.assertIsNone(create_template.call_args.kwargs["source_input_map"])


if __name__ == "__main__":
    unittest.main()
