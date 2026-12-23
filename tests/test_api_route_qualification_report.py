from __future__ import annotations

import copy
import json
from pathlib import Path
import tempfile
import unittest

from api_l2_evaluation import score_results
from api_l2_taxonomy import FINDING_TARGETS, TAXONOMY_SHA256
import api_route_qualification


ROUTE = {
    "provider_id": "provider-test",
    "endpoint": "https://relay.invalid/v1",
    "protocol": "openai-responses",
    "model": "model-test",
    "profile_sha256": "1" * 64,
    "grant_categories": ["book_knowledge", "source_text", "translation_text"],
}


def _held_out_evaluation():
    return {
        "schema": "translatorai.api-l2-held-out-evaluation.v3",
        "split": "held_out",
        "route": dict(ROUTE),
        "policy_sha256": "2" * 64,
        "taxonomy_sha256": TAXONOMY_SHA256,
        "evaluation_config_sha256": "3" * 64,
        "held_out_packet_sha256": "4" * 64,
        "held_out_key_sha256": "5" * 64,
        "independence_audit_sha256": "7" * 64,
        "held_out_results_sha256": "6" * 64,
        "case_count": 118,
        "missing_result_count": 0,
        "abstained_result_count": 0,
        "mapped_verdict_mismatch_count": 0,
        "severity_counts": {
            "severe": {"detected_units": 59, "eligible_units": 59},
            "major": {"detected_units": 29, "eligible_units": 29},
            "minor": {"detected_units": 9, "eligible_units": 9},
        },
        "finding_code_counts": {
            code: {"detected_units": 1, "eligible_units": 1}
            for code in sorted(FINDING_TARGETS)
        },
        "clean_case_count": 59,
        "clean_case_reviewed_count": 59,
        "clean_case_false_positive_count": 0,
    }


class ApiRouteQualificationReportTests(unittest.TestCase):
    def test_report_binds_the_whole_packet_independence_audit_digest(self):
        report = api_route_qualification.build_route_qualification_report(
            _held_out_evaluation()
        )

        self.assertEqual(
            report["schema"],
            "translatorai.api-l2-route-qualification-report.v3",
        )
        self.assertEqual(report["independence_audit_sha256"], "7" * 64)

    def test_builder_emits_report_only_from_held_out_evaluation(self):
        self.assertTrue(
            hasattr(api_route_qualification, "build_route_qualification_report"),
            "route-bound qualification report builder is not implemented",
        )
        report = api_route_qualification.build_route_qualification_report(
            _held_out_evaluation()
        )

        self.assertEqual(
            report["schema"],
            "translatorai.api-l2-route-qualification-report.v3",
        )
        self.assertEqual(report["status"], "qualified")
        self.assertTrue(report["qualification_claim_allowed"])
        self.assertEqual(report["route"], ROUTE)
        self.assertEqual(report["taxonomy_sha256"], TAXONOMY_SHA256)
        self.assertEqual(report["held_out_results_sha256"], "6" * 64)
        self.assertEqual(
            set(report["finding_code_recall"]),
            set(FINDING_TARGETS),
        )
        self.assertTrue(
            all(rate == 1.0 for rate in report["finding_code_recall"].values())
        )
        self.assertAlmostEqual(
            report["confidence_bounds"]["severe_recall_lower_95"],
            0.950492390111773,
            places=12,
        )
        self.assertAlmostEqual(
            report["confidence_bounds"]["major_recall_lower_95"],
            0.9018553723227043,
            places=12,
        )
        self.assertAlmostEqual(
            report["confidence_bounds"]["minor_recall_lower_95"],
            0.7168711644368865,
            places=12,
        )
        self.assertAlmostEqual(
            report["confidence_bounds"]["clean_false_positive_upper_95"],
            0.049507609888227,
            places=12,
        )

    def test_validator_rechecks_route_and_evidence_bindings(self):
        report = api_route_qualification.build_route_qualification_report(
            _held_out_evaluation()
        )
        self.assertTrue(
            hasattr(
                api_route_qualification,
                "validate_route_qualification_report",
            ),
            "route-bound qualification report validator is not implemented",
        )
        loaded = api_route_qualification.validate_route_qualification_report(
            report,
            expected_route=ROUTE,
            expected_policy_sha256="2" * 64,
            expected_evaluation_config_sha256="3" * 64,
            expected_independence_audit_sha256="7" * 64,
            expected_held_out_results_sha256="6" * 64,
        )
        self.assertEqual(loaded, report)

    def test_report_rejects_missing_code_and_tampered_descriptive_recall(self):
        report = api_route_qualification.build_route_qualification_report(
            _held_out_evaluation()
        )
        missing_code = copy.deepcopy(report)
        missing_code["finding_code_counts"].pop(next(iter(FINDING_TARGETS)))
        with self.assertRaises(api_route_qualification.RouteQualificationReportError):
            api_route_qualification.validate_route_qualification_report(
                missing_code,
                expected_route=ROUTE,
                expected_policy_sha256="2" * 64,
                expected_evaluation_config_sha256="3" * 64,
                expected_independence_audit_sha256="7" * 64,
                expected_held_out_results_sha256="6" * 64,
            )

        tampered_recall = copy.deepcopy(report)
        tampered_recall["finding_code_recall"]["fidelity.semantic_shift"] = 0.0
        with self.assertRaises(api_route_qualification.RouteQualificationReportError):
            api_route_qualification.validate_route_qualification_report(
                tampered_recall,
                expected_route=ROUTE,
                expected_policy_sha256="2" * 64,
                expected_evaluation_config_sha256="3" * 64,
                expected_independence_audit_sha256="7" * 64,
                expected_held_out_results_sha256="6" * 64,
            )

    def test_descriptive_code_recall_does_not_add_a_qualification_gate(self):
        evaluation = _held_out_evaluation()
        evaluation["finding_code_counts"]["fidelity.semantic_shift"][
            "detected_units"
        ] = 0
        report = api_route_qualification.build_route_qualification_report(
            evaluation
        )

        self.assertEqual(report["status"], "qualified")
        self.assertTrue(report["qualification_claim_allowed"])
        self.assertEqual(
            report["finding_code_recall"]["fidelity.semantic_shift"],
            0.0,
        )

    def test_previous_evaluation_version_is_rejected(self):
        previous = _held_out_evaluation()
        previous["schema"] = "translatorai.api-l2-held-out-evaluation.v2"
        with self.assertRaises(
            api_route_qualification.RouteQualificationReportError
        ):
            api_route_qualification.build_route_qualification_report(previous)

    def test_validator_rejects_route_policy_taxonomy_config_and_result_drift(self):
        report = api_route_qualification.build_route_qualification_report(
            _held_out_evaluation()
        )
        self.assertTrue(
            hasattr(
                api_route_qualification,
                "validate_route_qualification_report",
            ),
            "route-bound qualification report validator is not implemented",
        )
        variants = (
            {
                "expected_route": {
                    **ROUTE,
                    "profile_sha256": "7" * 64,
                },
                "expected_policy_sha256": "2" * 64,
                "expected_taxonomy_sha256": TAXONOMY_SHA256,
                "expected_evaluation_config_sha256": "3" * 64,
                "expected_independence_audit_sha256": "7" * 64,
                "expected_held_out_results_sha256": "6" * 64,
            },
            {
                "expected_route": ROUTE,
                "expected_policy_sha256": "8" * 64,
                "expected_taxonomy_sha256": TAXONOMY_SHA256,
                "expected_evaluation_config_sha256": "3" * 64,
                "expected_independence_audit_sha256": "7" * 64,
                "expected_held_out_results_sha256": "6" * 64,
            },
            {
                "expected_route": ROUTE,
                "expected_policy_sha256": "2" * 64,
                "expected_taxonomy_sha256": "9" * 64,
                "expected_evaluation_config_sha256": "3" * 64,
                "expected_independence_audit_sha256": "7" * 64,
                "expected_held_out_results_sha256": "6" * 64,
            },
            {
                "expected_route": ROUTE,
                "expected_policy_sha256": "2" * 64,
                "expected_taxonomy_sha256": TAXONOMY_SHA256,
                "expected_evaluation_config_sha256": "a" * 64,
                "expected_independence_audit_sha256": "7" * 64,
                "expected_held_out_results_sha256": "6" * 64,
            },
            {
                "expected_route": ROUTE,
                "expected_policy_sha256": "2" * 64,
                "expected_taxonomy_sha256": TAXONOMY_SHA256,
                "expected_evaluation_config_sha256": "3" * 64,
                "expected_independence_audit_sha256": "7" * 64,
                "expected_held_out_results_sha256": "b" * 64,
            },
        )
        for expected in variants:
            with self.subTest(expected=expected):
                with self.assertRaises(
                    api_route_qualification.RouteQualificationReportError
                ):
                    api_route_qualification.validate_route_qualification_report(
                        report,
                        **expected,
                    )

    def test_validator_rejects_tampered_metrics_and_unknown_fields(self):
        report = api_route_qualification.build_route_qualification_report(
            _held_out_evaluation()
        )
        self.assertTrue(
            hasattr(
                api_route_qualification,
                "validate_route_qualification_report",
            ),
            "route-bound qualification report validator is not implemented",
        )
        for name, mutate in (
            (
                "confidence-bound",
                lambda value: value["confidence_bounds"].update(
                    severe_recall_lower_95=0.99
                ),
            ),
            (
                "claim-flag",
                lambda value: value.update(
                    qualification_claim_allowed=False
                ),
            ),
            (
                "integer-claim-flag",
                lambda value: value.update(
                    qualification_claim_allowed=1
                ),
            ),
            ("extra-field", lambda value: value.update(extra="unexpected")),
        ):
            with self.subTest(case=name):
                changed = copy.deepcopy(report)
                mutate(changed)
                with self.assertRaises(
                    api_route_qualification.RouteQualificationReportError
                ):
                    api_route_qualification.validate_route_qualification_report(
                        changed,
                        expected_route=ROUTE,
                        expected_policy_sha256="2" * 64,
                        expected_evaluation_config_sha256="3" * 64,
                        expected_independence_audit_sha256="7" * 64,
                        expected_held_out_results_sha256="6" * 64,
                    )

    def test_validator_rejects_development_report_v4(self):
        fixtures = Path(__file__).parent / "fixtures" / "local_l2"
        packet = json.loads(
            (fixtures / "development.packet.json").read_text(encoding="utf-8")
        )
        answer_key = json.loads(
            (fixtures / "development.answer-key.json").read_text(
                encoding="utf-8"
            )
        )
        development_report = score_results(packet, answer_key, [])
        self.assertTrue(
            hasattr(
                api_route_qualification,
                "validate_route_qualification_report",
            ),
            "route-bound qualification report validator is not implemented",
        )
        with self.assertRaises(
            api_route_qualification.RouteQualificationReportError
        ):
            api_route_qualification.validate_route_qualification_report(
                development_report,
                expected_route=ROUTE,
                expected_policy_sha256="2" * 64,
                expected_evaluation_config_sha256="3" * 64,
                expected_independence_audit_sha256="7" * 64,
                expected_held_out_results_sha256="6" * 64,
            )

    def test_json_loader_rejects_duplicate_keys_and_non_finite_numbers(self):
        self.assertTrue(
            hasattr(api_route_qualification, "load_route_qualification_report"),
            "route qualification report JSON loader is not implemented",
        )
        valid_report = api_route_qualification.build_route_qualification_report(
            _held_out_evaluation()
        )
        binding = {
            "expected_route": ROUTE,
            "expected_policy_sha256": "2" * 64,
            "expected_evaluation_config_sha256": "3" * 64,
            "expected_independence_audit_sha256": "7" * 64,
            "expected_held_out_results_sha256": "6" * 64,
        }
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            valid_path = root / "valid.json"
            valid_path.write_text(
                json.dumps(valid_report, sort_keys=True),
                encoding="utf-8",
            )
            loaded = api_route_qualification.load_route_qualification_report(
                valid_path,
                **binding,
            )
            self.assertEqual(loaded, valid_report)

            invalid_documents = {
                "duplicate-key": (
                    '{"schema":"translatorai.api-l2-route-qualification-report.v1",'
                    '"schema":"translatorai.api-l2-route-qualification-report.v1"}'
                ),
                "non-finite": '{"value":NaN}',
            }
            for name, document in invalid_documents.items():
                with self.subTest(case=name):
                    path = root / f"{name}.json"
                    path.write_text(document, encoding="utf-8")
                    with self.assertRaises(
                        api_route_qualification.RouteQualificationReportError
                    ):
                        api_route_qualification.load_route_qualification_report(
                            path,
                            **binding,
                        )

    def test_builder_keeps_failed_or_incomplete_evidence_unqualified(self):
        builder = api_route_qualification.build_route_qualification_report
        variants = (
            (
                "severe-below-bound",
                lambda value: value["severity_counts"]["severe"].update(
                    detected_units=58
                ),
            ),
            (
                "missing-result",
                lambda value: value.update(missing_result_count=1),
            ),
            (
                "abstention",
                lambda value: value.update(abstained_result_count=1),
            ),
            (
                "mapped-verdict-mismatch",
                lambda value: value.update(mapped_verdict_mismatch_count=1),
            ),
            (
                "unreviewed-clean-case",
                lambda value: value.update(clean_case_reviewed_count=58),
            ),
        )
        for name, mutate in variants:
            with self.subTest(case=name):
                evaluation = _held_out_evaluation()
                mutate(evaluation)
                report = builder(evaluation)
                self.assertEqual(report["status"], "not_qualified")
                self.assertFalse(report["qualification_claim_allowed"])

    def test_partial_recall_uses_the_exact_one_sided_binomial_lower_bound(self):
        evaluation = _held_out_evaluation()
        evaluation["severity_counts"]["severe"] = {
            "detected_units": 1,
            "eligible_units": 2,
        }
        report = api_route_qualification.build_route_qualification_report(
            evaluation
        )

        self.assertAlmostEqual(
            report["confidence_bounds"]["severe_recall_lower_95"],
            0.025320565519103666,
            places=12,
        )

    def test_partial_clean_false_positive_uses_the_exact_upper_bound(self):
        evaluation = _held_out_evaluation()
        evaluation["clean_case_count"] = 2
        evaluation["clean_case_reviewed_count"] = 2
        evaluation["clean_case_false_positive_count"] = 1
        report = api_route_qualification.build_route_qualification_report(
            evaluation
        )

        self.assertAlmostEqual(
            report["confidence_bounds"]["clean_false_positive_upper_95"],
            0.9746794344808963,
            places=12,
        )

    def test_builder_maps_invalid_route_data_to_report_error(self):
        evaluation = _held_out_evaluation()
        evaluation["route"]["endpoint"] = "https://user:secret@relay.invalid"

        with self.assertRaises(
            api_route_qualification.RouteQualificationReportError
        ):
            api_route_qualification.build_route_qualification_report(evaluation)

    def test_builder_rejects_severity_units_outside_positive_case_count(self):
        evaluation = _held_out_evaluation()
        evaluation["severity_counts"]["severe"]["eligible_units"] = 60

        with self.assertRaises(
            api_route_qualification.RouteQualificationReportError
        ):
            api_route_qualification.build_route_qualification_report(evaluation)

    def test_builder_rejects_development_and_unversioned_evaluations(self):
        builder = api_route_qualification.build_route_qualification_report
        for name, mutate in (
            (
                "development-split",
                lambda value: value.update(split="development"),
            ),
            (
                "wrong-schema",
                lambda value: value.update(
                    schema="translatorai.synthetic-api-l2-report.development.v4"
                ),
            ),
            ("unknown-field", lambda value: value.update(extra=True)),
        ):
            with self.subTest(case=name):
                evaluation = _held_out_evaluation()
                mutate(evaluation)
                with self.assertRaises(
                    api_route_qualification.RouteQualificationReportError
                ):
                    builder(evaluation)


if __name__ == "__main__":
    unittest.main()
