import copy
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts.label_tm_decision import main
from tm_decision_labeling import (
    LABEL_SHEET_SCHEMA,
    LabelSheetError,
    NeedsAdjudication,
    review_label_sheet,
    review_label_sheet_with_scores,
    validate_label_sheet,
)
from tm_decision_trial import (
    TrialStateError,
    _write_manifest,
    load_trial_input,
    validate_trial_input,
)


def _sheet():
    return {
        "schema": LABEL_SHEET_SCHEMA,
        "experiment": {
            "dataset_id": "synthetic-label-study",
            "cosine_index_id": "synthetic-cosine",
        },
        "split": "development",
        "labeling_protocol_id": "manual-pair-v1",
        "records": [
            {
                "query_id": "dev-q-001",
                "query": "synthetic query",
                "candidate_ids": ["tm-a", "tm-b"],
                "cosine_order": ["tm-a", "tm-b"],
                "candidates": {
                    "tm-a": {
                        "raw": "synthetic source a",
                        "translated": "synthetic translation a",
                    },
                    "tm-b": {
                        "raw": "synthetic source b",
                        "translated": "synthetic translation b",
                    },
                },
            }
        ],
    }


class GeminiDecisionLabelingTests(unittest.TestCase):
    def test_review_randomizes_display_and_preserves_candidate_identity(self):
        worksheet = validate_label_sheet(_sheet())
        answers = iter(("y", "y", "4", "n", "n", "0"))
        shown = io.StringIO()

        labeled = review_label_sheet(
            worksheet,
            "a" * 64,
            "reviewer-01",
            input_fn=lambda _: next(answers),
            output=shown,
            shuffle=lambda values: values.reverse(),
            reviewed_at_utc="2026-11-25T00:00:00Z",
        )

        judgments = labeled["records"][0]["judgments"]
        self.assertEqual(
            judgments,
            {
                "tm-a": {
                    "relevant": False,
                    "translation_faithful": False,
                },
                "tm-b": {
                    "relevant": True,
                    "translation_faithful": True,
                },
            },
        )
        self.assertEqual(labeled["records"][0]["cosine_order"], ["tm-a", "tm-b"])
        self.assertEqual(
            labeled["label_review_receipt"]["judgment_count"],
            2,
        )
        self.assertNotIn("tm-a", shown.getvalue())
        self.assertNotIn("tm-b", shown.getvalue())
        self.assertLess(
            shown.getvalue().index("synthetic source b"),
            shown.getvalue().index("synthetic source a"),
        )
        self.assertEqual(
            validate_trial_input(labeled)["label_review_receipt"]["reviewer_label"],
            "reviewer-01",
        )

    def test_uncertain_judgment_stops_without_forcing_a_binary_label(self):
        worksheet = validate_label_sheet(_sheet())

        with self.assertRaises(NeedsAdjudication):
            review_label_sheet(
                worksheet,
                "b" * 64,
                "reviewer-01",
                input_fn=lambda _: "u",
                output=io.StringIO(),
                shuffle=lambda values: None,
            )

    def test_collects_rank_blind_score_labels_with_shared_receipt(self):
        worksheet = validate_label_sheet(_sheet())
        answers = iter(("y", "y", "4", "n", "n", "0"))
        trial, score_labels = review_label_sheet_with_scores(
            worksheet,
            "f" * 64,
            "reviewer-01",
            input_fn=lambda _: next(answers),
            output=io.StringIO(),
            shuffle=lambda values: values.reverse(),
            reviewed_at_utc="2026-11-25T00:00:00Z",
        )

        self.assertEqual(
            score_labels["schema"],
            "translatorai.tm-decision-human-score-labels.v1",
        )
        self.assertEqual(
            score_labels["label_review_receipt"],
            trial["label_review_receipt"],
        )
        judgments = score_labels["records"][0]["judgments"]
        self.assertEqual(judgments["tm-b"]["reusability_score"], 4)
        self.assertEqual(judgments["tm-a"]["reusability_score"], 0)
        self.assertEqual(
            {
                candidate_id: {
                    "relevant": item["relevant"],
                    "translation_faithful": item["translation_faithful"],
                }
                for candidate_id, item in judgments.items()
            },
            trial["records"][0]["judgments"],
        )

    def test_label_sheet_rejects_provider_outputs_and_unknown_fields(self):
        invalid = _sheet()
        invalid["records"][0]["decision_scores"] = {"tm-a": 0.99}
        with self.assertRaises(LabelSheetError):
            validate_label_sheet(invalid)

        invalid = _sheet()
        invalid["model_output"] = "synthetic"
        with self.assertRaises(LabelSheetError):
            validate_label_sheet(invalid)

    def test_script_creates_trial_input_without_provider_access(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            worksheet_path = root / "worksheet.json"
            output_path = root / "labeled.json"
            worksheet_path.write_text(
                json.dumps(_sheet()),
                encoding="utf-8",
            )
            answers = iter(("y", "y", "4", "n", "n", "0"))
            output = io.StringIO()
            with patch("builtins.input", side_effect=lambda _: next(answers)):
                with redirect_stdout(output):
                    result = main(
                        [
                            str(worksheet_path),
                            str(output_path),
                            "--reviewer",
                            "reviewer-01",
                        ]
                    )

            self.assertEqual(result, 0)
            self.assertTrue(output_path.is_file())
            score_output_path = root / "labeled.human-scores.json"
            self.assertTrue(score_output_path.is_file())
            labeled, digest = load_trial_input(output_path)
            self.assertEqual(
                labeled["label_review_receipt"]["reviewer_label"],
                "reviewer-01",
            )
            self.assertEqual(
                digest,
                hashlib.sha256(output_path.read_bytes()).hexdigest(),
            )
            self.assertEqual(
                output_path.read_text(encoding="utf-8").count("synthetic source"),
                2,
            )
            score_labels = json.loads(
                score_output_path.read_text(encoding="utf-8")
            )
            self.assertEqual(
                score_labels["label_review_receipt"],
                labeled["label_review_receipt"],
            )
            self.assertNotIn("synthetic source", score_output_path.read_text(encoding="utf-8"))
            self.assertIn("reviewer_identity_authenticated\": false", output.getvalue())

    def test_trial_manifest_binds_label_receipt_identity(self):
        sheet = validate_label_sheet(_sheet())
        answers = iter(("y", "y", "4", "n", "n", "0"))
        labeled = review_label_sheet(
            sheet,
            "c" * 64,
            "reviewer-01",
            input_fn=lambda _: next(answers),
            output=io.StringIO(),
            shuffle=lambda values: None,
            reviewed_at_utc="2026-11-25T00:00:00Z",
        )
        trial = validate_trial_input(labeled)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            manifest_path = _write_manifest(trial, "d" * 64, output)
            held_out_sheet = _sheet()
            held_out_sheet["split"] = "held_out"
            held_out_sheet["records"][0]["query_id"] = "test-q-001"
            held_out_answers = iter(("y", "y", "4", "n", "n", "0"))
            held_out_labeled = review_label_sheet(
                validate_label_sheet(held_out_sheet),
                "e" * 64,
                "reviewer-02",
                input_fn=lambda _: next(held_out_answers),
                output=io.StringIO(),
                shuffle=lambda values: None,
                reviewed_at_utc="2026-11-25T00:01:00Z",
            )
            held_out_trial = validate_trial_input(held_out_labeled)
            _write_manifest(held_out_trial, "f" * 64, output)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(
                set(manifest["label_review_receipts"]),
                {"development", "held_out"},
            )
            self.assertEqual(
                manifest["label_review_receipts"]["development"],
                trial["label_review_receipt"],
            )
            self.assertEqual(
                manifest["label_review_receipts"]["held_out"],
                held_out_trial["label_review_receipt"],
            )
            changed = copy.deepcopy(trial)
            changed["label_review_receipt"]["reviewer_label"] = "reviewer-02"
            with self.assertRaises(TrialStateError):
                _write_manifest(changed, "d" * 64, output)


if __name__ == "__main__":
    unittest.main()
