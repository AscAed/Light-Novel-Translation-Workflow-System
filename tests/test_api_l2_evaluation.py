import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from api_l2_evaluation import (
    ApiL2EvaluationError,
    DIMENSION_REVIEW_TARGET,
    OPTIMIZATION_POTENTIALS,
    RESULT_SCHEMA,
    VERDICTS,
    build_reviewer_request,
    evaluate_files,
    score_results,
    validate_packet,
    validate_reviewer_result,
)
from scripts.evaluate_api_l2_synthetic import main
from translation_review import _REVIEW_CHECKS
from translation_review_state import REVIEW_STAGES


FIXTURES = Path(__file__).parent / "fixtures" / "local_l2"


def make_result(case_id, findings=(), *, status=None):
    stage_verdicts = {stage: "inconclusive" for stage in REVIEW_STAGES}
    publication_checks = {check: "inconclusive" for check in _REVIEW_CHECKS}
    if findings:
        for finding in findings:
            target_type, target = DIMENSION_REVIEW_TARGET[finding["dimension"]].split(
                ":", 1
            )
            verdicts = stage_verdicts if target_type == "stage" else publication_checks
            verdicts[target] = "fail"
        result_status = "reviewed"
    elif status == "abstain":
        result_status = "abstain"
    else:
        stage_verdicts = {stage: "pass" for stage in REVIEW_STAGES}
        publication_checks = {check: "pass" for check in _REVIEW_CHECKS}
        result_status = "reviewed"
    return {
        "schema": RESULT_SCHEMA,
        "case_id": case_id,
        "status": status or result_status,
        "stage_verdicts": stage_verdicts,
        "publication_checks": publication_checks,
        "optimization_potential": "none",
        "findings": list(findings),
    }


class ApiL2EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = json.loads(
            (FIXTURES / "development.packet.json").read_text(encoding="utf-8")
        )
        cls.key = json.loads(
            (FIXTURES / "development.answer-key.json").read_text(encoding="utf-8")
        )

    def test_request_contains_only_case_input_and_no_answer_key_fields(self):
        case = validate_packet(self.packet)["l2-dev-02"]
        request = build_reviewer_request(case)
        encoded = json.dumps(request, ensure_ascii=False)
        self.assertEqual(
            set(request),
            {
                "task",
                "rubric_status",
                "reviewer_result_schema",
                "review_stages",
                "publication_check_names",
                "verdict_levels",
                "optimization_potential_levels",
                "dimensions",
                "dimension_review_target",
                "severity_definitions",
                "severity_levels",
                "anchor_format",
                "case_id",
                "source",
                "candidate",
            },
        )
        self.assertEqual(request["rubric_status"], "provisional_development_only")
        self.assertEqual(request["reviewer_result_schema"], RESULT_SCHEMA)
        self.assertEqual(set(request["review_stages"]), set(REVIEW_STAGES))
        self.assertEqual(
            set(request["publication_check_names"]), set(_REVIEW_CHECKS)
        )
        self.assertEqual(set(request["verdict_levels"]), VERDICTS)
        self.assertEqual(
            set(request["optimization_potential_levels"]),
            OPTIMIZATION_POTENTIALS,
        )
        self.assertNotIn("answer", encoded.casefold())
        self.assertNotIn("negation_reversed", encoded)

    def test_reviewer_result_requires_registered_finding_and_valid_anchor(self):
        case = validate_packet(self.packet)["l2-dev-02"]
        finding = {
            "dimension": "semantic_fidelity",
            "severity": "major",
            "anchor": "candidate.paragraphs.0",
        }
        result = make_result(case["id"], [finding])
        self.assertEqual(
            validate_reviewer_result(json.dumps(result), case),
            result,
        )
        invalid_findings = (
            [{**result["findings"][0], "dimension": "unregistered"}],
            [{**result["findings"][0], "anchor": "candidate.paragraphs.5"}],
            [{**result["findings"][0], "quote": "unexpected field"}],
        )
        for findings in invalid_findings:
            with self.subTest(findings=findings), self.assertRaises(ApiL2EvaluationError):
                validate_reviewer_result(
                    json.dumps({**result, "findings": findings}), case
                )

    def test_unrelated_finding_does_not_count_as_positive_case_detection(self):
        case = validate_packet(self.packet)["l2-dev-02"]
        result = make_result(
            case["id"],
            [{
                "dimension": "paragraphs",
                "severity": "minor",
                "anchor": "candidate.paragraphs.0",
            }],
        )
        report = score_results(self.packet, self.key, [result])
        self.assertEqual(report["positive_case_detection_rate"], 0.0)
        self.assertEqual(report["all_finding_recall"], 0.0)
        self.assertEqual(report["false_positive_findings"], 1)

    def test_reviewer_result_requires_complete_formal_verdict_maps(self):
        case = validate_packet(self.packet)["l2-dev-01"]
        result = make_result(case["id"])
        incomplete_stages = dict(result["stage_verdicts"])
        incomplete_stages.pop("fluency")
        invalid_results = (
            {**result, "schema": "unknown"},
            {**result, "stage_verdicts": incomplete_stages},
            {
                **result,
                "publication_checks": {
                    **result["publication_checks"],
                    "format": "unknown",
                },
            },
            {
                **result,
                "status": "reviewed",
                "stage_verdicts": {
                    stage: "inconclusive" for stage in REVIEW_STAGES
                },
                "publication_checks": {
                    check: "inconclusive" for check in _REVIEW_CHECKS
                },
            },
            {
                **result,
                "status": "abstain",
                "publication_checks": {
                    **result["publication_checks"],
                    "format": "pass",
                },
            },
        )
        for invalid in invalid_results:
            with self.subTest(invalid=invalid), self.assertRaises(
                ApiL2EvaluationError
            ):
                validate_reviewer_result(json.dumps(invalid), case)

    def test_rejects_duplicate_case_ids_and_extra_case_content(self):
        duplicate = {
            **self.packet,
            "cases": [*self.packet["cases"], self.packet["cases"][0]],
        }
        with self.assertRaises(ApiL2EvaluationError):
            validate_packet(duplicate)
        extra = {
            **self.packet,
            "cases": [
                {**self.packet["cases"][0], "answer_key": []},
                *self.packet["cases"][1:],
            ],
        }
        with self.assertRaises(ApiL2EvaluationError):
            validate_packet(extra)
        held_out = {**self.packet, "split": "held_out"}
        with self.assertRaises(ApiL2EvaluationError):
            validate_packet(held_out)
        key_split_mismatch = {**self.key, "split": "held_out"}
        with self.assertRaises(ApiL2EvaluationError):
            score_results(self.packet, key_split_mismatch, [])
        duplicate_results = [
            {"case_id": "l2-dev-01", "status": "reviewed", "findings": []},
            {"case_id": "l2-dev-01", "status": "reviewed", "findings": []},
        ]
        with self.assertRaises(ApiL2EvaluationError):
            score_results(self.packet, self.key, duplicate_results)

    def test_rejects_answer_key_anchor_outside_packet(self):
        key = json.loads(json.dumps(self.key))
        key["cases"][1]["findings"][0]["anchor"] = "candidate.paragraphs.4"
        with self.assertRaises(ApiL2EvaluationError):
            score_results(self.packet, key, [])

    def test_scores_development_findings_and_keeps_qualification_false(self):
        results = []
        for row in self.key["cases"]:
            results.append(
                make_result(
                    row["id"],
                    [
                        {
                            key: finding[key]
                            for key in ("dimension", "severity", "anchor")
                        }
                        for finding in row["findings"]
                    ],
                )
            )
        report = score_results(self.packet, self.key, results)
        self.assertEqual(report["case_count"], 6)
        self.assertEqual(report["positive_case_count"], 5)
        self.assertEqual(report["clean_case_count"], 1)
        self.assertEqual(report["observed_result_count"], 6)
        self.assertEqual(report["scored_case_count"], 6)
        self.assertEqual(report["clean_case_reviewed_count"], 1)
        self.assertEqual(report["clean_case_abstained_count"], 0)
        self.assertEqual(report["clean_case_missing_result_count"], 0)
        self.assertIsNone(report["severe_finding_recall"])
        self.assertEqual(report["major_finding_recall"], 1.0)
        self.assertEqual(report["minor_finding_recall"], 1.0)
        self.assertEqual(report["gold_findings_by_severity"]["severe"], 0)
        self.assertEqual(report["all_finding_recall"], 1.0)
        self.assertEqual(report["positive_case_detection_rate"], 1.0)
        self.assertEqual(report["clean_case_false_positive_rate"], 0.0)
        self.assertEqual(
            report["verdict_counts"]["stage:fidelity"]["fail"], 3
        )
        self.assertEqual(
            sum(report["verdict_counts"]["check:format"].values()), 6
        )
        self.assertEqual(report["schema"], "translatorai.synthetic-api-l2-report.development.v2")
        self.assertEqual(report["reviewer_result_schema"], RESULT_SCHEMA)
        self.assertFalse(report["qualification_claim_allowed"])

    def test_severe_recall_is_reported_without_a_passing_threshold(self):
        key = json.loads(json.dumps(self.key))
        key["cases"][1]["findings"][0]["severity"] = "severe"
        case = validate_packet(self.packet)["l2-dev-02"]
        results = [make_result(case["id"], [{
            "dimension": "semantic_fidelity",
            "severity": "severe",
            "anchor": "candidate.paragraphs.0",
        }])]
        report = score_results(self.packet, key, results)
        self.assertEqual(report["severe_finding_recall"], 1.0)
        self.assertEqual(report["gold_findings_by_severity"]["severe"], 1)
        self.assertFalse(report["qualification_claim_allowed"])

    def test_scores_missing_and_abstained_results_without_claiming_qualification(self):
        case = validate_packet(self.packet)["l2-dev-02"]
        results = [make_result(case["id"], status="abstain")]
        report = score_results(self.packet, self.key, results)
        self.assertEqual(report["missing_results"], 5)
        self.assertEqual(report["observed_result_count"], 1)
        self.assertEqual(report["scored_case_count"], 1)
        self.assertEqual(report["abstained_case_count"], 1)
        self.assertEqual(report["clean_case_reviewed_count"], 0)
        self.assertEqual(report["clean_case_abstained_count"], 0)
        self.assertEqual(report["clean_case_missing_result_count"], 1)
        self.assertIsNone(report["clean_case_false_positive_rate"])
        self.assertEqual(report["abstention_rate"], 1 / 6)
        self.assertEqual(report["major_finding_recall"], 0.0)
        self.assertFalse(report["qualification_claim_allowed"])

    def test_cli_is_development_only_and_report_omits_case_text(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            packet = root / "packet.json"
            key = root / "key.json"
            results = root / "results.json"
            packet.write_text(json.dumps(self.packet), encoding="utf-8")
            key.write_text(json.dumps(self.key), encoding="utf-8")
            results.write_text("[]", encoding="utf-8")
            args = [str(packet), str(key), str(results), "--split", "development"]
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(args), 0)
            report = json.loads(output.getvalue())
            self.assertEqual(report["split"], "development")
            self.assertNotIn("開館のお知らせ", output.getvalue())
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main([str(packet), str(key), str(results), "--split", "held_out"])

    def test_file_evaluation_rejects_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            packet = root / "packet.json"
            key = root / "key.json"
            results = root / "results.json"
            packet.write_text(json.dumps(self.packet), encoding="utf-8")
            key.write_text(json.dumps(self.key), encoding="utf-8")
            results.write_text('[{"case_id":"x","case_id":"y"}]', encoding="utf-8")
            with self.assertRaises(ApiL2EvaluationError):
                evaluate_files(packet, key, results)


if __name__ == "__main__":
    unittest.main()
