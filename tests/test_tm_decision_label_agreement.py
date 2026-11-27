import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.compare_tm_decision_labels import main
from tm_decision_evaluation import (
    LABEL_AGREEMENT_REPORT_SCHEMA,
    evaluate_human_label_agreement,
)
from tm_reusability_rubric import (
    TM_REUSABILITY_SCORE_LABEL_SCHEMA,
    TM_REUSABILITY_SCORE_POLICY_ID,
)


def _labels(
    reviewer,
    *,
    relevant=None,
    faithful=None,
    scores=None,
    worksheet_sha256="a" * 64,
):
    candidate_ids = ["candidate-a", "candidate-b", "candidate-c", "candidate-d"]
    relevant = relevant or [True, True, False, False]
    faithful = faithful or [True, False, True, False]
    scores = scores or [0, 0, 4, 4]
    judgments = {
        candidate_id: {
            "relevant": relevant[index],
            "translation_faithful": faithful[index],
            "reusability_score": scores[index],
        }
        for index, candidate_id in enumerate(candidate_ids)
    }
    return {
        "schema": TM_REUSABILITY_SCORE_LABEL_SCHEMA,
        "experiment": {
            "dataset_id": "synthetic-dataset",
            "cosine_index_id": "synthetic-index",
        },
        "split": "development",
        "labels_reviewed": True,
        "labeling_protocol_id": "synthetic-review-v1",
        "score_policy_id": TM_REUSABILITY_SCORE_POLICY_ID,
        "label_review_receipt": {
            "schema": "translatorai.tm-decision-label-review.v1",
            "reviewer_label": reviewer,
            "reviewed_at_utc": "2026-11-26T00:00:00Z",
            "worksheet_sha256": worksheet_sha256,
            "judgment_count": len(candidate_ids),
        },
        "records": [
            {
                "query_id": "query-synthetic-1",
                "candidate_ids": candidate_ids,
                "judgments": judgments,
            }
        ],
    }


class TranslationMemoryDecisionLabelAgreementTests(unittest.TestCase):
    def test_perfect_agreement_is_reported_without_identifying_labels(self):
        first = _labels("reviewer-01")
        second = _labels("reviewer-02")

        report = evaluate_human_label_agreement(first, second)
        serialized = json.dumps(report, sort_keys=True)

        self.assertEqual(report["schema"], LABEL_AGREEMENT_REPORT_SCHEMA)
        self.assertEqual(report["query_count"], 1)
        self.assertEqual(report["candidate_label_count"], 4)
        for metrics in report["agreement"].values():
            self.assertEqual(metrics["exact_agreement_rate"], 1.0)
        self.assertEqual(report["agreement"]["relevant"]["cohen_kappa"], 1.0)
        self.assertEqual(
            report["agreement"]["reusability_score"]["quadratic_weighted_kappa"],
            1.0,
        )
        for private_identifier in (
            "reviewer-01",
            "reviewer-02",
            "query-synthetic-1",
            "candidate-a",
            "worksheet_sha256",
        ):
            self.assertNotIn(private_identifier, serialized)

    def test_reports_binary_kappa_and_quadratic_ordinal_kappa(self):
        first = _labels(
            "reviewer-01",
            relevant=[True, True, False, False],
            scores=[0, 0, 4, 4],
        )
        second = _labels(
            "reviewer-02",
            relevant=[True, False, True, False],
            scores=[0, 4, 0, 4],
        )

        report = evaluate_human_label_agreement(first, second)

        self.assertEqual(
            report["agreement"]["relevant"]["exact_agreement_rate"],
            0.5,
        )
        self.assertEqual(report["agreement"]["relevant"]["cohen_kappa"], 0.0)
        self.assertEqual(
            report["agreement"]["reusability_score"]["exact_agreement_rate"],
            0.5,
        )
        self.assertEqual(
            report["agreement"]["reusability_score"]["within_one_level_agreement_rate"],
            0.5,
        )
        self.assertEqual(
            report["agreement"]["reusability_score"][
                "quadratic_weighted_kappa"
            ],
            0.0,
        )

    def test_undefined_kappa_is_null_for_degenerate_marginals(self):
        first = _labels(
            "reviewer-01",
            relevant=[True, True, True, True],
            faithful=[False, False, False, False],
            scores=[2, 2, 2, 2],
        )
        second = _labels(
            "reviewer-02",
            relevant=[True, True, True, True],
            faithful=[False, False, False, False],
            scores=[2, 2, 2, 2],
        )

        report = evaluate_human_label_agreement(first, second)

        self.assertEqual(report["agreement"]["relevant"]["exact_agreement_rate"], 1.0)
        self.assertIsNone(report["agreement"]["relevant"]["cohen_kappa"])
        self.assertIsNone(
            report["agreement"]["reusability_score"][
                "quadratic_weighted_kappa"
            ]
        )

    def test_rejects_same_reviewer_or_different_worksheet(self):
        with self.assertRaisesRegex(ValueError, "distinct reviewer"):
            evaluate_human_label_agreement(
                _labels("reviewer-01"),
                _labels("REVIEWER-01"),
            )
        with self.assertRaisesRegex(ValueError, "same worksheet"):
            evaluate_human_label_agreement(
                _labels("reviewer-01"),
                _labels("reviewer-02", worksheet_sha256="b" * 64),
            )

    def test_rejects_different_query_or_candidate_coverage(self):
        different_query = _labels("reviewer-02")
        different_query["records"][0]["query_id"] = "query-other"
        with self.assertRaisesRegex(ValueError, "same queries"):
            evaluate_human_label_agreement(
                _labels("reviewer-01"),
                different_query,
            )

        different_candidate = _labels("reviewer-02")
        different_candidate["records"][0]["candidate_ids"][0] = "candidate-other"
        different_candidate["records"][0]["judgments"]["candidate-other"] = (
            different_candidate["records"][0]["judgments"].pop("candidate-a")
        )
        with self.assertRaisesRegex(ValueError, "candidate identities"):
            evaluate_human_label_agreement(
                _labels("reviewer-01"),
                different_candidate,
            )

    def test_rejects_invalid_score_and_non_string_split(self):
        invalid_score = _labels("reviewer-01")
        invalid_score["records"][0]["judgments"]["candidate-a"][
            "reusability_score"
        ] = True
        with self.assertRaisesRegex(ValueError, "integers from 0 to 4"):
            evaluate_human_label_agreement(
                invalid_score,
                _labels("reviewer-02"),
            )

        invalid_split = _labels("reviewer-01")
        invalid_split["split"] = []
        with self.assertRaisesRegex(ValueError, "selected split"):
            evaluate_human_label_agreement(
                invalid_split,
                _labels("reviewer-02"),
            )

    def test_cli_reads_private_sidecars_and_prints_only_aggregate_report(self):
        with tempfile.TemporaryDirectory() as directory:
            first_path = Path(directory) / "first.json"
            second_path = Path(directory) / "second.json"
            first_path.write_text(json.dumps(_labels("reviewer-01")), encoding="utf-8")
            second_path.write_text(json.dumps(_labels("reviewer-02")), encoding="utf-8")
            output = io.StringIO()
            error = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
                result = main([str(first_path), str(second_path)])

        self.assertEqual(result, 0)
        self.assertEqual(error.getvalue(), "")
        report = json.loads(output.getvalue())
        self.assertEqual(report["schema"], LABEL_AGREEMENT_REPORT_SCHEMA)
        self.assertNotIn("candidate-a", output.getvalue())

    def test_cli_rejects_duplicate_json_fields_without_echoing_input(self):
        with tempfile.TemporaryDirectory() as directory:
            first_path = Path(directory) / "first.json"
            second_path = Path(directory) / "second.json"
            first_path.write_text('{"schema":"a","schema":"b"}', encoding="utf-8")
            second_path.write_text(json.dumps(_labels("reviewer-02")), encoding="utf-8")
            output = io.StringIO()
            error = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
                result = main([str(first_path), str(second_path)])

        self.assertEqual(result, 2)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("no report was produced", error.getvalue())
        self.assertNotIn('"schema":"a"', error.getvalue())

    def test_script_subprocess_emits_only_aggregate_report(self):
        with tempfile.TemporaryDirectory() as directory:
            first_path = Path(directory) / "first.json"
            second_path = Path(directory) / "second.json"
            first_path.write_text(json.dumps(_labels("reviewer-01")), encoding="utf-8")
            second_path.write_text(json.dumps(_labels("reviewer-02")), encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(
                        Path(__file__).resolve().parent.parent
                        / "scripts"
                        / "compare_tm_decision_labels.py"
                    ),
                    str(first_path),
                    str(second_path),
                ],
                check=False,
                shell=False,
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["schema"], LABEL_AGREEMENT_REPORT_SCHEMA)
        self.assertNotIn("query-synthetic-1", result.stdout)
        self.assertNotIn("reviewer-01", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_cli_rejects_repository_paths(self):
        repository_file = Path(__file__).resolve().parent.parent / "README.md"
        with self.assertRaisesRegex(ValueError, "outside the repository"):
            from scripts.compare_tm_decision_labels import _private_input_path

            _private_input_path(repository_file)


if __name__ == "__main__":
    unittest.main()
