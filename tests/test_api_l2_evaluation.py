import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from api_l2_evaluation import (
    ApiL2EvaluationError,
    OPTIMIZATION_POTENTIALS,
    RESULT_SCHEMA,
    VERDICTS,
    build_reviewer_request,
    case_content_sha256,
    evaluate_files,
    score_results,
    validate_packet,
    validate_reviewer_result,
)
from api_l2_taxonomy import FINDING_TARGETS, TAXONOMY_ID, TAXONOMY_SHA256
from scripts.evaluate_api_l2_synthetic import main
from translation_review import _REVIEW_CHECKS
from translation_review_state import REVIEW_STAGES


FIXTURES = Path(__file__).parent / "fixtures" / "local_l2"


def canonical_sha256(value):
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def make_result(case, findings=(), *, status=None):
    case_id = case["id"]
    stage_verdicts = {stage: "pass" for stage in REVIEW_STAGES}
    publication_checks = {
        check: ("inconclusive" if check == "sensitive_content" else "pass")
        for check in _REVIEW_CHECKS
    }
    if findings:
        for finding in findings:
            target = FINDING_TARGETS[finding["code"]]
            stage_verdicts[target["stage"]] = "fail"
            publication_checks[target["check"]] = "fail"
        result_status = "reviewed"
    elif status == "abstain":
        stage_verdicts = {stage: "inconclusive" for stage in REVIEW_STAGES}
        publication_checks = {
            check: "inconclusive" for check in _REVIEW_CHECKS
        }
        result_status = "abstain"
    else:
        result_status = "reviewed"
    return {
        "schema": RESULT_SCHEMA,
        "case_id": case_id,
        "case_sha256": case_content_sha256(case),
        "request_sha256": build_reviewer_request(case)["request_sha256"],
        "taxonomy_id": TAXONOMY_ID,
        "taxonomy_sha256": TAXONOMY_SHA256,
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
                "taxonomy_id",
                "taxonomy_sha256",
                "reviewer_result_schema",
                "review_stages",
                "publication_check_names",
                "verdict_levels",
                "optimization_potential_levels",
                "finding_codes",
                "severity_definitions",
                "severity_levels",
                "anchor_format",
                "case_id",
                "case_sha256",
                "request_sha256",
                "source",
                "candidate",
            },
        )
        self.assertEqual(
            request["rubric_status"],
            "ai_adjudicated_taxonomy_v1_development_only",
        )
        self.assertEqual(request["taxonomy_id"], TAXONOMY_ID)
        self.assertEqual(request["taxonomy_sha256"], TAXONOMY_SHA256)
        self.assertEqual(request["reviewer_result_schema"], RESULT_SCHEMA)
        self.assertIn(
            "<ruby>base<rt>reading</rt></ruby>",
            request["task"],
        )
        self.assertIn(
            "ordinary Chinese localization need not preserve Japanese ruby",
            request["task"],
        )
        self.assertEqual(request["case_sha256"], case_content_sha256(case))
        unsigned_request = {
            key: value for key, value in request.items() if key != "request_sha256"
        }
        self.assertEqual(
            request["request_sha256"], canonical_sha256(unsigned_request)
        )
        self.assertEqual(set(request["review_stages"]), set(REVIEW_STAGES))
        self.assertEqual(
            set(request["publication_check_names"]), set(_REVIEW_CHECKS)
        )
        self.assertEqual(set(request["verdict_levels"]), VERDICTS)
        self.assertEqual(
            set(request["optimization_potential_levels"]),
            OPTIMIZATION_POTENTIALS,
        )
        self.assertEqual(set(request["finding_codes"]), set(FINDING_TARGETS))
        self.assertNotIn("answer", encoded.casefold())
        self.assertNotIn("negation_reversed", encoded)

    def test_reviewer_result_requires_registered_finding_and_valid_anchor(self):
        case = validate_packet(self.packet)["l2-dev-02"]
        finding = {
            "code": "fidelity.semantic_shift",
            "severity": "major",
            "anchor": "candidate.paragraphs.0",
        }
        result = make_result(case, [finding])
        self.assertEqual(
            validate_reviewer_result(json.dumps(result), case),
            result,
        )
        invalid_findings = (
            [{**result["findings"][0], "code": "unregistered"}],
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
            case,
            [{
                "code": "format.structure_mismatch",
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
        result = make_result(case)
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

    def test_reviewer_result_rejects_taxonomy_mismatch(self):
        case = validate_packet(self.packet)["l2-dev-01"]
        result = make_result(case)
        for field, value in (
            ("taxonomy_id", "translatorai.api-l2-finding-taxonomy.v0"),
            ("taxonomy_sha256", "0" * 64),
        ):
            with self.subTest(field=field), self.assertRaises(ApiL2EvaluationError):
                validate_reviewer_result(json.dumps({**result, field: value}), case)

    def test_reviewer_result_is_bound_to_case_content(self):
        case = validate_packet(self.packet)["l2-dev-01"]
        result = make_result(case)
        changed_case = {
            **case,
            "candidate": {
                **case["candidate"],
                "title": "revised title",
            },
        }
        with self.assertRaises(ApiL2EvaluationError):
            validate_reviewer_result(json.dumps(result), changed_case)

    def test_reviewer_result_is_bound_to_request_content(self):
        case = validate_packet(self.packet)["l2-dev-01"]
        result = make_result(case)
        changed_request = build_reviewer_request(case)
        changed_request["task"] += " Apply the updated reviewer instructions."
        changed_request["request_sha256"] = canonical_sha256(
            {
                key: value
                for key, value in changed_request.items()
                if key != "request_sha256"
            }
        )
        with patch(
            "api_l2_evaluation.build_reviewer_request",
            return_value=changed_request,
        ):
            with self.assertRaises(ApiL2EvaluationError):
                validate_reviewer_result(json.dumps(result), case)

    def test_scorer_rejects_result_bound_to_a_different_request(self):
        case = validate_packet(self.packet)["l2-dev-01"]
        result = make_result(case)
        result["request_sha256"] = "0" * 64
        with self.assertRaises(ApiL2EvaluationError):
            score_results(self.packet, self.key, [result])

    def test_development_verdict_scoring_detects_policy_guess(self):
        case = validate_packet(self.packet)["l2-dev-01"]
        result = make_result(case)
        result["publication_checks"]["sensitive_content"] = "pass"
        report = score_results(self.packet, self.key, [result])
        self.assertEqual(
            report["verdict_accuracy"]["check:sensitive_content"]["correct"],
            0,
        )
        self.assertEqual(
            report["verdict_accuracy"]["check:sensitive_content"]["incorrect"],
            1,
        )

    def test_finding_requires_its_mapped_stage_and_check_to_fail(self):
        case = validate_packet(self.packet)["l2-dev-02"]
        finding = {
            "code": "fidelity.semantic_shift",
            "severity": "severe",
            "anchor": "candidate.paragraphs.0",
        }
        result = make_result(case, [finding])
        result["publication_checks"]["fidelity"] = "pass"
        with self.assertRaises(ApiL2EvaluationError):
            validate_reviewer_result(json.dumps(result), case)

        key = json.loads(json.dumps(self.key))
        key["cases"][1]["publication_checks"]["fidelity"] = "pass"
        with self.assertRaises(ApiL2EvaluationError):
            score_results(self.packet, key, [])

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

    def test_answer_key_is_bound_to_packet_content_not_only_case_ids(self):
        changed_packet = json.loads(json.dumps(self.packet))
        changed_packet["cases"][0]["candidate"]["title"] += " revised"
        with self.assertRaises(ApiL2EvaluationError):
            score_results(changed_packet, self.key, [])

    def test_rejects_legacy_answer_key_without_packet_binding(self):
        legacy_key = {
            **self.key,
            "schema": "translatorai.synthetic-api-l2-key.development.v2",
        }
        legacy_key.pop("packet_content_sha256")
        with self.assertRaises(ApiL2EvaluationError):
            score_results(self.packet, legacy_key, [])

    def test_development_seed_has_adjudicated_code_and_severity_coverage(self):
        findings = [
            finding
            for row in self.key["cases"]
            for finding in row["findings"]
        ]
        self.assertEqual(
            {finding["code"] for finding in findings},
            {
                "fidelity.semantic_shift",
                "completeness.omission",
                "completeness.unsupported_addition",
                "terminology.inconsistent_or_wrong",
                "fluency.language_error",
                "style.character_voice_mismatch",
                "style.narrative_voice_mismatch",
                "fidelity.ruby_reading_loss",
            },
        )
        self.assertEqual(
            {
                severity: sum(
                    finding["severity"] == severity for finding in findings
                )
                for severity in ("severe", "major", "minor")
            },
            {"severe": 1, "major": 7, "minor": 1},
        )
        self.assertEqual(
            sum(not row["findings"] for row in self.key["cases"]),
            3,
        )

    def test_scores_development_findings_and_keeps_qualification_false(self):
        results = []
        packet_cases = validate_packet(self.packet)
        for row in self.key["cases"]:
            results.append(
                make_result(
                    packet_cases[row["id"]],
                    [
                        {
                            key: finding[key]
                            for key in ("code", "severity", "anchor")
                        }
                        for finding in row["findings"]
                    ],
                )
            )
        report = score_results(self.packet, self.key, results)
        self.assertEqual(report["case_count"], 12)
        self.assertEqual(report["positive_case_count"], 9)
        self.assertEqual(report["clean_case_count"], 3)
        self.assertEqual(report["observed_result_count"], 12)
        self.assertEqual(report["scored_case_count"], 12)
        self.assertEqual(report["clean_case_reviewed_count"], 3)
        self.assertEqual(report["clean_case_abstained_count"], 0)
        self.assertEqual(report["clean_case_missing_result_count"], 0)
        self.assertEqual(report["severe_finding_recall"], 1.0)
        self.assertEqual(report["major_finding_recall"], 1.0)
        self.assertEqual(report["minor_finding_recall"], 1.0)
        self.assertEqual(report["gold_findings_by_severity"]["severe"], 1)
        self.assertEqual(report["gold_findings_by_severity"]["major"], 7)
        self.assertEqual(report["gold_findings_by_severity"]["minor"], 1)
        self.assertEqual(report["all_finding_recall"], 1.0)
        self.assertEqual(report["positive_case_detection_rate"], 1.0)
        self.assertEqual(report["clean_case_false_positive_rate"], 0.0)
        self.assertEqual(
            report["verdict_counts"]["stage:fidelity"]["fail"], 6
        )
        self.assertEqual(
            sum(report["verdict_counts"]["check:format"].values()), 12
        )
        self.assertEqual(
            report["verdict_accuracy"]["stage:fidelity"]["correct"],
            12,
        )
        self.assertEqual(
            report["verdict_accuracy"]["check:sensitive_content"]["accuracy"],
            1.0,
        )
        self.assertEqual(
            report["schema"],
            "translatorai.synthetic-api-l2-report.development.v4",
        )
        self.assertEqual(report["taxonomy_id"], TAXONOMY_ID)
        self.assertEqual(report["taxonomy_sha256"], TAXONOMY_SHA256)
        self.assertEqual(
            report["packet_content_sha256"],
            self.key["packet_content_sha256"],
        )
        self.assertEqual(report["reviewer_result_schema"], RESULT_SCHEMA)
        self.assertFalse(report["qualification_claim_allowed"])

    def test_severe_recall_is_reported_without_a_passing_threshold(self):
        key = json.loads(json.dumps(self.key))
        key["cases"][1]["findings"][0]["severity"] = "severe"
        case = validate_packet(self.packet)["l2-dev-02"]
        results = [make_result(case, [{
            "code": "fidelity.semantic_shift",
            "severity": "severe",
            "anchor": "candidate.paragraphs.0",
        }])]
        report = score_results(self.packet, key, results)
        self.assertEqual(report["severe_finding_recall"], 1.0)
        self.assertEqual(report["gold_findings_by_severity"]["severe"], 1)
        self.assertFalse(report["qualification_claim_allowed"])

    def test_scores_missing_and_abstained_results_without_claiming_qualification(self):
        case = validate_packet(self.packet)["l2-dev-02"]
        results = [make_result(case, status="abstain")]
        report = score_results(self.packet, self.key, results)
        self.assertEqual(report["missing_results"], 11)
        self.assertEqual(report["observed_result_count"], 1)
        self.assertEqual(report["scored_case_count"], 1)
        self.assertEqual(report["abstained_case_count"], 1)
        self.assertEqual(report["clean_case_reviewed_count"], 0)
        self.assertEqual(report["clean_case_abstained_count"], 0)
        self.assertEqual(report["clean_case_missing_result_count"], 3)
        self.assertIsNone(report["clean_case_false_positive_rate"])
        self.assertEqual(report["abstention_rate"], 1 / 12)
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
