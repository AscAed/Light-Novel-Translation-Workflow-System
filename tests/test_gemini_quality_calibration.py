import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from gemini_quality_calibration import (
    CalibrationInputError,
    analyze_development_review_forms,
    load_development_calibration_materials,
)
from scripts import evaluate_gemini_quality_calibration as evaluator


def _review_form(reviewer_id, *, omit_item=None, include_control=False):
    packet, key, _, _ = load_development_calibration_materials()
    rows = []
    for case in packet["cases"]:
        matching_items = [
            (index, item)
            for index, item in enumerate(key["items"])
            if item["case_id"] == case["case_id"] and index != omit_item
        ]
        matching_controls = [
            item
            for item in key["controls"]
            if include_control and item["case_id"] == case["case_id"]
        ]
        entries = [
            (
                "error",
                item["category"],
                item["severity"],
                item["source_anchor"],
                item["candidate_anchor"],
                "Synthetic reviewer rationale that must not enter the report.",
                "high",
            )
            for _, item in matching_items
        ]
        entries.extend(
            (
                "error",
                "style",
                "minor",
                control["source_anchor"],
                control["candidate_anchor"],
                "Intentional false-positive control for evaluator coverage.",
                "medium",
            )
            for control in matching_controls
        )
        if not entries:
            entries = [("no_error", "", "", "", "", "", "")]
        for (
            finding_type,
            category,
            severity,
            source_anchor,
            candidate_anchor,
            rationale,
            confidence,
        ) in entries:
            rows.append(
                {
                    "case_id": case["case_id"],
                    "reviewer_id": reviewer_id,
                    "finding_type": finding_type,
                    "category": category,
                    "severity": severity,
                    "source_anchor": source_anchor,
                    "candidate_anchor": candidate_anchor,
                    "rationale": rationale,
                    "confidence": confidence,
                    "adequacy_1_to_5": "2",
                    "fluency_1_to_5": "3",
                    "voice_1_to_5": "3",
                }
            )
    output = io.StringIO(newline="")
    writer = csv.DictWriter(
        output,
        fieldnames=(
            "case_id",
            "reviewer_id",
            "finding_type",
            "category",
            "severity",
            "source_anchor",
            "candidate_anchor",
            "rationale",
            "confidence",
            "adequacy_1_to_5",
            "fluency_1_to_5",
            "voice_1_to_5",
        ),
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


class GeminiQualityCalibrationTests(unittest.TestCase):
    def test_report_summarizes_detection_severity_controls_and_agreement(self):
        report = analyze_development_review_forms(
            (
                _review_form("reviewer-alpha", include_control=True),
                _review_form("reviewer-beta", omit_item=1),
            )
        )

        self.assertEqual("development", report["split"])
        self.assertEqual(2, report["reviewer_count"])
        self.assertEqual(
            {(4, 1), (3, 0)},
            {
                (
                    reviewer["seeded_items_detected"],
                    reviewer["control_false_positive_count"],
                )
                for reviewer in report["reviewers"]
            },
        )
        complete_reviewer = next(
            reviewer
            for reviewer in report["reviewers"]
            if reviewer["seeded_items_detected"] == 4
        )
        partial_reviewer = next(
            reviewer
            for reviewer in report["reviewers"]
            if reviewer["seeded_items_detected"] == 3
        )
        self.assertEqual(3, complete_reviewer["severe_items_detected"])
        self.assertEqual(1.0, complete_reviewer["seeded_detection_rate"])
        self.assertEqual(0.75, partial_reviewer["seeded_detection_rate"])
        self.assertEqual(
            0.75,
            report["inter_reviewer"]["seeded_detection_agreement_rate"],
        )
        self.assertEqual(
            0.0,
            report["inter_reviewer"]["control_decision_agreement_rate"],
        )
        serialized = json.dumps(report, ensure_ascii=True)
        for private_text in (
            "reviewer-alpha",
            "reviewer-beta",
            "Synthetic reviewer rationale",
            "Yuki",
            "莎拉",
            "development.answer-key.json",
        ):
            self.assertNotIn(private_text, serialized)

    def test_unmatched_error_is_reported_without_forcing_a_gold_match(self):
        form = _review_form("reviewer-alpha")
        packet, _, _, _ = load_development_calibration_materials()
        rows = list(csv.DictReader(io.StringIO(form.decode("utf-8"))))
        rows.append(
            {
                "case_id": packet["cases"][0]["case_id"],
                "reviewer_id": "reviewer-alpha",
                "finding_type": "error",
                "category": "meaning",
                "severity": "major",
                "source_anchor": "青い糸が封の端から伸びていた",
                "candidate_anchor": "一根蓝线从封口垂下来",
                "rationale": "Unkeyed issue that needs adjudication.",
                "confidence": "low",
                "adequacy_1_to_5": "2",
                "fluency_1_to_5": "3",
                "voice_1_to_5": "3",
            }
        )
        output = io.StringIO(newline="")
        writer = csv.DictWriter(
            output,
            fieldnames=rows[0].keys(),
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)

        report = analyze_development_review_forms(
            (output.getvalue().encode("utf-8"), _review_form("reviewer-beta"))
        )
        self.assertEqual(
            1,
            max(
                reviewer["unmatched_error_count"]
                for reviewer in report["reviewers"]
            ),
        )

    def test_rejects_duplicate_reviewer_and_held_out_case(self):
        form = _review_form("reviewer-alpha")
        with self.assertRaisesRegex(CalibrationInputError, "distinct"):
            analyze_development_review_forms((form, form))

        held_out_form = form.replace(b"dev-a-01", b"held-b-01")
        with self.assertRaisesRegex(CalibrationInputError, "non-development"):
            analyze_development_review_forms(
                (held_out_form, _review_form("reviewer-beta"))
            )

    def test_material_loader_reads_only_development_packet_and_key(self):
        original_read_bytes = Path.read_bytes
        read_paths = []
        forms = (
            _review_form("reviewer-alpha"),
            _review_form("reviewer-beta"),
        )

        def record_read(path):
            read_paths.append(path.name)
            return original_read_bytes(path)

        with patch.object(Path, "read_bytes", record_read):
            analyze_development_review_forms(forms)

        self.assertCountEqual(
            [
                "development.packet.json",
                "development.answer-key.json",
            ],
            read_paths,
        )

    def test_rejects_conflicting_case_dispositions(self):
        form = _review_form("reviewer-alpha")
        rows = list(csv.DictReader(io.StringIO(form.decode("utf-8"))))
        rows.append(
            {
                "case_id": "dev-a-01",
                "reviewer_id": "reviewer-alpha",
                "finding_type": "no_error",
                "category": "",
                "severity": "",
                "source_anchor": "",
                "candidate_anchor": "",
                "rationale": "",
                "confidence": "",
                "adequacy_1_to_5": "2",
                "fluency_1_to_5": "3",
                "voice_1_to_5": "3",
            }
        )
        output = io.StringIO(newline="")
        writer = csv.DictWriter(
            output,
            fieldnames=rows[0].keys(),
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)
        with self.assertRaisesRegex(CalibrationInputError, "conflicting"):
            analyze_development_review_forms(
                (output.getvalue().encode("utf-8"), _review_form("reviewer-beta"))
            )

    def test_cli_writes_external_report_only_after_exact_confirmation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            form_paths = []
            for index, reviewer_id in enumerate(
                ("reviewer-alpha", "reviewer-beta"),
                start=1,
            ):
                path = root / f"reviewer-{index}.csv"
                path.write_bytes(_review_form(reviewer_id))
                form_paths.append(path)
            target = root / "report.json"
            args = [
                "--review-form",
                str(form_paths[0]),
                "--review-form",
                str(form_paths[1]),
                "--output",
                str(target),
            ]
            with patch("builtins.input", return_value="wrong"):
                self.assertEqual(130, evaluator.main(args))
            self.assertFalse(target.exists())

            with patch(
                "builtins.input",
                return_value="ANALYZE DEVELOPMENT CALIBRATION",
            ):
                self.assertEqual(0, evaluator.main(args))
            report = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(2, report["reviewer_count"])
            with patch(
                "builtins.input",
                return_value="ANALYZE DEVELOPMENT CALIBRATION",
            ):
                self.assertEqual(2, evaluator.main(args))
            self.assertEqual(2, json.loads(target.read_text())["reviewer_count"])

    def test_cli_rejects_repository_inputs_and_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            form = root / "reviewer.csv"
            form.write_bytes(_review_form("reviewer-alpha"))
            with self.assertRaisesRegex(ValueError, "outside the repository"):
                evaluator._resolve_external_new_output(
                    str(evaluator.REPO_ROOT / "not-created-calibration.json")
                )
            with self.assertRaisesRegex(ValueError, "outside the repository"):
                evaluator._resolve_external_input(
                    str(evaluator.REPO_ROOT / "README.md")
                )


if __name__ == "__main__":
    unittest.main()
