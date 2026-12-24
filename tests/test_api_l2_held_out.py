from __future__ import annotations

import copy
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import multiprocessing
import os
from pathlib import Path
import re
import tempfile
import unittest

from translation_review import _REVIEW_CHECKS
from translation_review_state import REVIEW_STAGES
from api_l2_taxonomy import FINDING_TARGETS, TAXONOMY_ID, TAXONOMY_SHA256
from api_route_qualification import build_route_qualification_report
from api_l2_held_out import (
    EVALUATION_CONFIG_SCHEMA,
    HELD_OUT_KEY_SCHEMA,
    HELD_OUT_PACKET_SCHEMA,
    REVIEWER_PROMPT_SHA256,
    REVIEW_POLICY_SHA256,
    HeldOutEvaluationError,
    canonical_sha256,
    build_held_out_reviewer_requests,
    load_saved_held_out_evaluation,
    lock_held_out_results,
    score_held_out_once,
    summarize_held_out_assignments,
    validate_held_out_packet,
    _score_units,
    _validate_config,
)


ROUTE = {
    "provider_id": "provider-test",
    "endpoint": "https://relay.invalid/v1",
    "protocol": "openai-responses",
    "model": "model-test",
    "profile_sha256": "1" * 64,
    "grant_categories": ["book_knowledge", "source_text", "translation_text"],
}
GENERATOR_ROUTE = {
    **ROUTE,
    "provider_id": "provider-generator-test",
    "endpoint": "https://generator-relay.invalid/v1",
    "protocol": "openai-compatible-chat",
    "model": "generator-model-test",
}


def _text(value):
    return {"title": "", "paragraphs": [value]}


def _context():
    return {
        "story_facts": [],
        "glossary": [],
        "character_voice_guides": [],
        "narrative_style_guides": [],
        "format_rules": [],
    }


def _packet():
    packet = {
        "schema": HELD_OUT_PACKET_SCHEMA,
        "packet_id": "held-out-synthetic-contract",
        "split": "held_out",
        "unit_definition": "independent_story_premise_cluster_v1",
        "cases": [
            {
                "id": "positive_a_1",
                "unit_id": "unit_a",
                "source": _text("source a one"),
                "candidate": _text("candidate a one"),
                "context": _context(),
            },
            {
                "id": "positive_a_2",
                "unit_id": "unit_a",
                "source": _text("source a two"),
                "candidate": _text("candidate a two"),
                "context": _context(),
            },
            {
                "id": "clean_b_1",
                "unit_id": "unit_b",
                "source": _text("source b one"),
                "candidate": _text("candidate b one"),
                "context": _context(),
            },
            {
                "id": "clean_b_2",
                "unit_id": "unit_b",
                "source": _text("source b two"),
                "candidate": _text("candidate b two"),
                "context": _context(),
            },
            {
                "id": "abstain_c",
                "unit_id": "unit_c",
                "source": _text("source c"),
                "candidate": _text("candidate c"),
                "context": _context(),
            },
            {
                "id": "missing_d",
                "unit_id": "unit_d",
                "source": _text("source d"),
                "candidate": _text("candidate d"),
                "context": _context(),
            },
        ],
    }
    units = {}
    for case in packet["cases"]:
        units.setdefault(case["unit_id"], []).append(case)
    packet["generation_manifest"] = {
        "schema": "translatorai.api-l2-held-out-generation-manifest.v2",
        "generator_route": copy.deepcopy(GENERATOR_ROUTE),
        "generator_route_sha256": canonical_sha256(GENERATOR_ROUTE),
        "generator_prompt_sha256": "a" * 64,
        "generator_config_sha256": "b" * 64,
        "units": [
            {
                "unit_id": unit_id,
                "premise": f"Distinct synthetic story premise for {unit_id}.",
                "generation_request_sha256": hashlib.sha256(
                    unit_id.encode("utf-8")
                ).hexdigest(),
                "case_ids": sorted(case["id"] for case in cases),
                "generated_content_sha256": canonical_sha256(
                    [
                        {
                            "id": case["id"],
                            "source": case["source"],
                            "candidate": case["candidate"],
                            "context": case["context"],
                        }
                        for case in sorted(cases, key=lambda row: row["id"])
                    ]
                ),
            }
            for unit_id, cases in sorted(units.items())
        ],
    }
    return packet


def _config():
    parameters = {"temperature": 0, "max_output_tokens": 4096}
    return {
        "schema": EVALUATION_CONFIG_SCHEMA,
        "config_id": "route-config-synthetic",
        "route": copy.deepcopy(ROUTE),
        "policy_sha256": REVIEW_POLICY_SHA256,
        "taxonomy_sha256": TAXONOMY_SHA256,
        "reviewer_prompt_sha256": REVIEWER_PROMPT_SHA256,
        "parameters": parameters,
        "stages": {
            "generation": {
                "route": copy.deepcopy(GENERATOR_ROUTE),
                "prompt_sha256": "b" * 64,
                "request_schema": (
                    "translatorai.api-l2-held-out-generation-request.v3"
                ),
                "result_schema": (
                    "translatorai.api-l2-held-out-generation-result.v2"
                ),
                "parameters": dict(parameters),
            },
            "independence_audit": {
                "route": copy.deepcopy(GENERATOR_ROUTE),
                "prompt_sha256": "c" * 64,
                "request_schema": (
                    "translatorai.api-l2-held-out-independence-audit-request.v2"
                ),
                "result_schema": (
                    "translatorai.api-l2-held-out-independence-audit-result.v2"
                ),
                "parameters": dict(parameters),
            },
            "adjudication": {
                "route": copy.deepcopy(GENERATOR_ROUTE),
                "prompt_sha256": "d" * 64,
                "request_schema": (
                    "translatorai.api-l2-held-out-adjudication-request.v4"
                ),
                "result_schema": (
                    "translatorai.api-l2-held-out-adjudication-result.v4"
                ),
                "parameters": dict(parameters),
            },
            "reviewer": {
                "route": copy.deepcopy(ROUTE),
                "prompt_sha256": REVIEWER_PROMPT_SHA256,
                "request_schema": (
                    "translatorai.api-l2-route-reviewer-request.v2"
                ),
                "result_schema": (
                    "translatorai.api-l2-route-reviewer-result.v2"
                ),
                "parameters": dict(parameters),
            },
        },
        "sample_plan": {
            "unit_definition": "independent_story_premise_cluster_v1",
            "counting_rule": "one_story_premise_cluster_per_unit",
            "min_independent_units": {
                "severe": 59,
                "major": 29,
                "minor": 9,
                "clean": 59,
            },
            "min_independent_units_by_finding_code": {
                code: 1 for code in sorted(FINDING_TARGETS)
            },
        },
        "qualification_rules": {
            "confidence_method": "one_sided_exact_binomial_95",
            "severity_recall_lower_bounds": {
                "severe": 0.95,
                "major": 0.90,
                "minor": 0.70,
            },
            "clean_false_positive_upper_bound": 0.05,
            "require_zero_missing_results": True,
            "require_zero_abstained_results": True,
            "require_zero_verdict_mismatches": True,
        },
    }


def _labels_for(case_id, findings=()):
    stage_verdicts = {stage: "pass" for stage in REVIEW_STAGES}
    publication_checks = {
        check: (
            "inconclusive" if check == "sensitive_content" else "pass"
        )
        for check in _REVIEW_CHECKS
    }
    for finding in findings:
        target = FINDING_TARGETS[finding["code"]]
        stage_verdicts[target["stage"]] = "fail"
        publication_checks[target["check"]] = "fail"
    return {
        "id": case_id,
        "findings": list(findings),
        "stage_verdicts": stage_verdicts,
        "publication_checks": publication_checks,
    }


def _result(request, findings=(), *, abstain=False):
    if abstain:
        stage_verdicts = {stage: "inconclusive" for stage in request["review_stages"]}
        publication_checks = {
            check: "inconclusive"
            for check in request["publication_check_names"]
        }
    else:
        stage_verdicts = {
            stage: "pass" for stage in request["review_stages"]
        }
        publication_checks = {
            check: (
                "inconclusive" if check == "sensitive_content" else "pass"
            )
            for check in request["publication_check_names"]
        }
        for finding in findings:
            target = FINDING_TARGETS[finding["code"]]
            stage_verdicts[target["stage"]] = "fail"
            publication_checks[target["check"]] = "fail"
    return {
        "schema": request["reviewer_result_schema"],
        "case_id": request["case_id"],
        "case_sha256": request["case_sha256"],
        "request_sha256": request["request_sha256"],
        "evaluation_config_sha256": request["evaluation_config_sha256"],
        "route_sha256": request["route_sha256"],
        "policy_sha256": request["policy_sha256"],
        "taxonomy_id": TAXONOMY_ID,
        "taxonomy_sha256": TAXONOMY_SHA256,
        "status": "abstain" if abstain else "reviewed",
        "stage_verdicts": stage_verdicts,
        "publication_checks": publication_checks,
        "optimization_potential": "none",
        "findings": list(findings),
    }


def _key(packet):
    findings = {
        "positive_a_1": [
            {
                "code": "fidelity.semantic_shift",
                "severity": "severe",
                "anchor": "candidate.paragraphs.0",
            },
            *[
                {
                    "code": code,
                    "severity": "major",
                    "anchor": "candidate.paragraphs.0",
                }
                for code in sorted(FINDING_TARGETS)
                if code != "fidelity.semantic_shift"
            ],
        ],
        "positive_a_2": [
            {
                "code": "completeness.omission",
                "severity": "severe",
                "anchor": "candidate.paragraphs.0",
            }
        ],
        "abstain_c": [
            {
                "code": "terminology.inconsistent_or_wrong",
                "severity": "major",
                "anchor": "candidate.paragraphs.0",
            }
        ],
        "missing_d": [
            {
                "code": "fluency.language_error",
                "severity": "minor",
                "anchor": "candidate.paragraphs.0",
            }
        ],
    }
    unit_adjudications = [
        {
            "unit_id": unit_id,
            "independent": True,
            "basis": "Synthetic independent source/candidate unit.",
            "request_sha256": hashlib.sha256(
                f"synthetic-request-{unit_id}".encode("utf-8")
            ).hexdigest(),
        }
        for unit_id in ("unit_a", "unit_b", "unit_c", "unit_d")
    ]
    return {
        "schema": HELD_OUT_KEY_SCHEMA,
        "key_id": "held-out-synthetic-key",
        "split": "held_out",
        "notice": "Synthetic contract test data; not route evidence.",
        "taxonomy_id": TAXONOMY_ID,
        "taxonomy_sha256": TAXONOMY_SHA256,
        "packet_content_sha256": canonical_sha256(packet),
        "adjudicator_prompt_sha256": "a" * 64,
        "adjudicator_requests_sha256": canonical_sha256(
            [
                {
                    "unit_id": row["unit_id"],
                    "request_sha256": row["request_sha256"],
                }
                for row in unit_adjudications
            ]
        ),
        "adjudicator_config_sha256": "b" * 64,
        "adjudication_mode": "api_blind",
        "adjudicator_route": copy.deepcopy(ROUTE),
        "adjudicator_route_sha256": canonical_sha256(ROUTE),
        "blind_to_reviewer_results": True,
        "independence_audit": {
            "schema": "translatorai.api-l2-held-out-independence-audit.v2",
            "packet_content_sha256": canonical_sha256(packet),
            "request_sha256": "c" * 64,
            "audit_config_sha256": "d" * 64,
            "audit_prompt_sha256": "e" * 64,
            "audit_route": copy.deepcopy(ROUTE),
            "audit_route_sha256": canonical_sha256(ROUTE),
            "unit_ids": sorted(
                {case["unit_id"] for case in packet["cases"]}
            ),
            "blind_to_reviewer_results": True,
            "independent": True,
            "basis": "AI reviewed the complete unit set without reviewer output.",
            "duplicate_groups": [],
        },
        "unit_adjudications": unit_adjudications,
        "cases": [
            {
                **_labels_for(case["id"], findings.get(case["id"], ())),
                "adjudication_note": "Synthetic AI adjudication note.",
            }
            for case in packet["cases"]
        ],
    }


def _results(packet, config):
    requests = build_held_out_reviewer_requests(packet, config)
    by_id = {request["case_id"]: request for request in requests}
    false_positive = {
        "code": "fluency.language_error",
        "severity": "minor",
        "anchor": "candidate.paragraphs.0",
    }
    return [
        _result(by_id["positive_a_1"], findings=[
            {
                "code": "fidelity.semantic_shift",
                "severity": "severe",
                "anchor": "candidate.paragraphs.0",
            }
        ]),
        _result(by_id["clean_b_1"], findings=[false_positive]),
        _result(by_id["clean_b_2"]),
        _result(by_id["abstain_c"], abstain=True),
    ]


class ApiL2HeldOutTests(unittest.TestCase):
    def setUp(self):
        self.packet = _packet()
        self.config = _config()
        self.config["sample_plan"]["min_independent_units"] = {
            "severe": 1,
            "major": 1,
            "minor": 1,
            "clean": 1,
        }
        self.results = _results(self.packet, self.config)
        self.key = _key(self.packet)
        self._tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tempdir.cleanup)
        self.temp_dir = self._tempdir.name
        self.results_path = self._write_json("reviewer-results.json", self.results)

    def test_assignment_summary_uses_only_adjudicated_key_for_strata(self):
        packet = copy.deepcopy(self.packet)
        for case in packet["cases"]:
            case["context"] = {
                "story_facts": ["Approved synthetic fact."],
                "glossary": ["Approved synthetic term."],
                "character_voice_guides": ["Synthetic voice rule."],
                "narrative_style_guides": ["Synthetic narrative rule."],
                "format_rules": ["Synthetic format rule."],
            }
        for unit in packet["generation_manifest"]["units"]:
            unit_cases = sorted(
                (
                    case
                    for case in packet["cases"]
                    if case["unit_id"] == unit["unit_id"]
                ),
                key=lambda case: case["id"],
            )
            unit["generated_content_sha256"] = canonical_sha256(
                [
                    {
                        "id": case["id"],
                        "source": case["source"],
                        "candidate": case["candidate"],
                        "context": case["context"],
                    }
                    for case in unit_cases
                ]
            )
        key = copy.deepcopy(self.key)
        key["packet_content_sha256"] = canonical_sha256(packet)
        key["independence_audit"]["packet_content_sha256"] = (
            key["packet_content_sha256"]
        )
        summary = summarize_held_out_assignments(packet, key)

        self.assertEqual(summary["packet_id"], packet["packet_id"])
        self.assertEqual(summary["key_id"], key["key_id"])
        self.assertRegex(
            summary["units"][0]["generation_request_sha256"],
            r"^[0-9a-f]{64}$",
        )
        self.assertEqual(
            summary["gold_strata"]["severity_units"]["severe"],
            ["unit_a"],
        )
        self.assertEqual(
            summary["gold_strata"]["code_units"]["fidelity.semantic_shift"],
            ["unit_a"],
        )
        self.assertEqual(
            summary["gold_strata"]["severity_code_overlap"]["severe"],
            {
                "completeness.omission": ["unit_a"],
                "fidelity.semantic_shift": ["unit_a"],
            },
        )
        self.assertNotIn("case_targets", summary)
        self.assertNotIn("qualification_ready", summary)
        self.assertEqual(
            summary["units"][0]["cases"][0]["context_field_presence"],
            {
                "character_voice_guides": True,
                "format_rules": True,
                "glossary": True,
                "narrative_style_guides": True,
                "story_facts": True,
            },
        )

    def test_assignment_summary_rejects_missing_key(self):
        with self.assertRaisesRegex(HeldOutEvaluationError, "answer key"):
            summarize_held_out_assignments(self.packet, None)

    def test_assignment_summary_rejects_packet_key_case_mismatch(self):
        key = copy.deepcopy(self.key)
        key["cases"][0]["id"] = "different_case"

        with self.assertRaisesRegex(HeldOutEvaluationError, "case IDs"):
            summarize_held_out_assignments(self.packet, key)

    def test_assignment_summary_rejects_duplicate_manifest_lineage(self):
        packet = copy.deepcopy(self.packet)
        packet["generation_manifest"]["units"][1]["unit_id"] = (
            packet["generation_manifest"]["units"][0]["unit_id"]
        )

        with self.assertRaisesRegex(HeldOutEvaluationError, "manifest"):
            summarize_held_out_assignments(packet, self.key)

    def test_assignment_summary_rejects_manifest_case_assignment_drift(self):
        packet = copy.deepcopy(self.packet)
        packet["generation_manifest"]["units"][0]["case_ids"][0] = "unknown_case"

        with self.assertRaisesRegex(HeldOutEvaluationError, "case coverage"):
            summarize_held_out_assignments(packet, self.key)

    def test_assignment_summary_rejects_missing_context_for_gold_code(self):
        packet = copy.deepcopy(self.packet)
        packet["cases"][0]["context"]["glossary"] = []
        first_unit = packet["generation_manifest"]["units"][0]
        unit_cases = sorted(
            (
                case
                for case in packet["cases"]
                if case["unit_id"] == first_unit["unit_id"]
            ),
            key=lambda case: case["id"],
        )
        first_unit["generated_content_sha256"] = canonical_sha256(
            [
                {
                    "id": case["id"],
                    "source": case["source"],
                    "candidate": case["candidate"],
                    "context": case["context"],
                }
                for case in unit_cases
            ]
        )
        key = copy.deepcopy(self.key)
        key["packet_content_sha256"] = canonical_sha256(packet)
        key["independence_audit"]["packet_content_sha256"] = (
            key["packet_content_sha256"]
        )

        with self.assertRaisesRegex(HeldOutEvaluationError, "required context"):
            summarize_held_out_assignments(packet, key)

    def _path(self, name):
        return Path(self.temp_dir) / name

    def _write_json(self, name, value):
        path = self._path(name)
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def _locked_run(self):
        packet_sha256, results_sha256 = lock_held_out_results(
            self.packet,
            self.config,
            self.results_path,
            self._path("results.lock.json"),
        )
        self.assertTrue(packet_sha256)
        self.assertTrue(results_sha256)
        key = copy.deepcopy(self.key)
        key["packet_content_sha256"] = canonical_sha256(self.packet)
        key_path = self._write_json("held-out.key.json", key)
        return key_path

    def test_held_out_key_binds_adjudication_prompt_and_requests(self):
        self.assertRegex(self.key["adjudicator_prompt_sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(self.key["adjudicator_requests_sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(self.key["adjudicator_config_sha256"], r"^[0-9a-f]{64}$")
        self.assertTrue(
            all(
                re.fullmatch(r"[0-9a-f]{64}", row["request_sha256"])
                for row in self.key["unit_adjudications"]
            )
        )

    def test_key_without_whole_packet_independence_audit_is_rejected(self):
        key_path = self._locked_run()
        key = json.loads(key_path.read_text(encoding="utf-8"))
        del key["independence_audit"]
        key_path.write_text(json.dumps(key), encoding="utf-8")

        with self.assertRaisesRegex(
            HeldOutEvaluationError,
            "independence audit",
        ):
            score_held_out_once(
                self.packet,
                self.config,
                self.results_path,
                self._path("results.lock.json"),
                key_path,
                self._path("."),
            )

    def test_key_rejects_adjudicator_request_digest_drift(self):
        key_path = self._locked_run()
        key = json.loads(key_path.read_text(encoding="utf-8"))
        key["adjudicator_requests_sha256"] = "f" * 64
        key_path.write_text(json.dumps(key), encoding="utf-8")

        with self.assertRaisesRegex(
            HeldOutEvaluationError,
            "adjudicator request digest",
        ):
            score_held_out_once(
                self.packet,
                self.config,
                self.results_path,
                self._path("results.lock.json"),
                key_path,
                self._path("."),
            )

        consumed = list(Path(self.temp_dir).glob("*.consumed.json"))
        self.assertEqual(len(consumed), 1)
        with self.assertRaisesRegex(HeldOutEvaluationError, "already consumed"):
            score_held_out_once(
                self.packet,
                self.config,
                self.results_path,
                self._path("results.lock.json"),
                key_path,
                self._path("."),
            )

    def test_reviewer_request_omits_unit_assignment_and_answer_material(self):
        requests = build_held_out_reviewer_requests(self.packet, self.config)
        self.assertEqual(len(requests), 6)
        for request in requests:
            self.assertNotIn("unit_id", request)
            self.assertNotIn("findings", request)
            self.assertNotIn("answer_key", request)
            self.assertEqual(
                set(request["case"]),
                {"source", "candidate", "context"},
            )
            self.assertEqual(request["split"], "held_out")

    def test_reviewer_request_includes_packet_bound_review_context(self):
        packet = copy.deepcopy(self.packet)
        packet["schema"] = "translatorai.api-l2-held-out-packet.v3"
        for case in packet["cases"]:
            case["context"] = {
                "story_facts": ["The station closes at six."],
                "glossary": ["駅長 must be translated as 站长."],
                "character_voice_guides": [],
                "narrative_style_guides": [],
                "format_rules": ["Preserve one source paragraph per candidate paragraph."],
            }
        packet["generation_manifest"]["schema"] = (
            "translatorai.api-l2-held-out-generation-manifest.v2"
        )
        for unit in packet["generation_manifest"]["units"]:
            unit_cases = sorted(
                (
                    case
                    for case in packet["cases"]
                    if case["unit_id"] == unit["unit_id"]
                ),
                key=lambda case: case["id"],
            )
            unit["generated_content_sha256"] = canonical_sha256(
                [
                    {
                        "id": case["id"],
                        "source": case["source"],
                        "candidate": case["candidate"],
                        "context": case["context"],
                    }
                    for case in unit_cases
                ]
            )

        request = build_held_out_reviewer_requests(packet, self.config)[0]

        self.assertEqual(request["policy_id"], "translatorai.api-l2-review-policy.v1")
        self.assertEqual(request["policy_sha256"], REVIEW_POLICY_SHA256)
        case = next(
            case
            for case in packet["cases"]
            if case["id"] == request["case_id"]
        )
        expected_context = case["context"]
        self.assertEqual(request["case"]["context"], expected_context)
        self.assertEqual(
            request["case_sha256"],
            canonical_sha256(
                {
                    "id": case["id"],
                    "source": case["source"],
                    "candidate": case["candidate"],
                    "context": expected_context,
                }
            ),
        )

    def test_reviewer_config_rejects_unrecognized_policy_digest(self):
        config = copy.deepcopy(self.config)
        config["policy_sha256"] = "f" * 64
        with self.assertRaisesRegex(
            HeldOutEvaluationError,
            "review policy digest",
        ):
            build_held_out_reviewer_requests(self.packet, config)

    def test_frozen_config_binds_all_api_stages_and_qualification_plan(self):
        frozen = {
            "schema": "translatorai.api-l2-evaluation-config.v3",
            "config_id": "route-config-frozen",
            "route": copy.deepcopy(ROUTE),
            "policy_sha256": REVIEW_POLICY_SHA256,
            "taxonomy_sha256": TAXONOMY_SHA256,
            "reviewer_prompt_sha256": REVIEWER_PROMPT_SHA256,
            "parameters": {
                "temperature": 0,
                "max_output_tokens": 4096,
            },
            "stages": {
                stage: {
                    "route": copy.deepcopy(
                        GENERATOR_ROUTE if stage != "reviewer" else ROUTE
                    ),
                    "prompt_sha256": "b" * 64,
                    "request_schema": {
                        "generation": (
                            "translatorai.api-l2-held-out-generation-request.v3"
                        ),
                        "independence_audit": (
                            "translatorai.api-l2-held-out-independence-audit-request.v2"
                        ),
                        "adjudication": (
                            "translatorai.api-l2-held-out-adjudication-request.v4"
                        ),
                        "reviewer": (
                            "translatorai.api-l2-route-reviewer-request.v2"
                        ),
                    }[stage],
                    "result_schema": {
                        "generation": (
                            "translatorai.api-l2-held-out-generation-result.v2"
                        ),
                        "independence_audit": (
                            "translatorai.api-l2-held-out-independence-audit-result.v2"
                        ),
                        "adjudication": (
                            "translatorai.api-l2-held-out-adjudication-result.v4"
                        ),
                        "reviewer": (
                            "translatorai.api-l2-route-reviewer-result.v2"
                        ),
                    }[stage],
                    "parameters": {
                        "temperature": 0,
                        "max_output_tokens": 4096,
                    },
                }
                for stage in (
                    "generation",
                    "independence_audit",
                    "adjudication",
                    "reviewer",
                )
            },
            "sample_plan": {
                "unit_definition": "independent_story_premise_cluster_v1",
                "counting_rule": "one_story_premise_cluster_per_unit",
                "min_independent_units": {
                    "severe": 59,
                    "major": 29,
                    "minor": 9,
                    "clean": 59,
                },
                "min_independent_units_by_finding_code": {
                    code: 1 for code in sorted(FINDING_TARGETS)
                },
            },
            "qualification_rules": {
                "confidence_method": "one_sided_exact_binomial_95",
                "severity_recall_lower_bounds": {
                    "severe": 0.95,
                    "major": 0.90,
                    "minor": 0.70,
                },
                "clean_false_positive_upper_bound": 0.05,
                "require_zero_missing_results": True,
                "require_zero_abstained_results": True,
                "require_zero_verdict_mismatches": True,
            },
        }

        normalized, digest, route_digest = _validate_config(frozen)

        self.assertEqual(normalized["schema"], frozen["schema"])
        self.assertEqual(normalized["sample_plan"]["min_independent_units"]["clean"], 59)
        self.assertEqual(
            set(
                normalized["sample_plan"][
                    "min_independent_units_by_finding_code"
                ]
            ),
            set(FINDING_TARGETS),
        )
        self.assertEqual(len(digest), 64)
        self.assertEqual(route_digest, canonical_sha256(ROUTE))

    def test_previous_config_version_is_rejected_for_code_coverage_contract(self):
        previous = _config()
        previous["schema"] = "translatorai.api-l2-evaluation-config.v2"
        with self.assertRaises(HeldOutEvaluationError):
            _validate_config(previous)

    def test_config_rejects_missing_or_invalid_finding_code_coverage(self):
        for mutate in (
            lambda config: config["sample_plan"][
                "min_independent_units_by_finding_code"
            ].pop(next(iter(config["sample_plan"][
                "min_independent_units_by_finding_code"
            ]))),
            lambda config: config["sample_plan"][
                "min_independent_units_by_finding_code"
            ].update({"taxonomy.unknown": 1}),
            lambda config: config["sample_plan"][
                "min_independent_units_by_finding_code"
            ].update({"fidelity.semantic_shift": 0}),
        ):
            candidate = _config()
            mutate(candidate)
            with self.assertRaises(HeldOutEvaluationError):
                _validate_config(candidate)

    def test_scorer_rejects_underfilled_severity_and_clean_strata(self):
        packet_cases = {
            "severe_case": {"unit_id": "severe_unit"},
            "major_case": {"unit_id": "major_unit"},
            "minor_case": {"unit_id": "minor_unit"},
            "clean_case": {"unit_id": "clean_unit"},
        }
        gold = {
            "severe_case": {
                "findings": {
                    ("fidelity.semantic_shift", "severe", "source.paragraphs.0")
                },
                "stage_verdicts": {},
                "publication_checks": {},
            },
            "major_case": {
                "findings": {
                    (code, "major", "source.paragraphs.0")
                    for code in FINDING_TARGETS
                },
                "stage_verdicts": {},
                "publication_checks": {},
            },
            "minor_case": {
                "findings": {
                    ("fluency.language_error", "minor", "source.paragraphs.0")
                },
                "stage_verdicts": {},
                "publication_checks": {},
            },
            "clean_case": {
                "findings": set(),
                "stage_verdicts": {},
                "publication_checks": {},
            },
        }
        results = {
            case_id: {
                "status": "reviewed",
                "findings": [
                    {"code": code, "severity": severity, "anchor": anchor}
                    for code, severity, anchor in case["findings"]
                ],
                "stage_verdicts": {},
                "publication_checks": {},
            }
            for case_id, case in gold.items()
        }
        with self.assertRaisesRegex(HeldOutEvaluationError, "sample minima"):
            _score_units(
                packet_cases,
                gold,
                results,
                {code: 1 for code in FINDING_TARGETS},
                {"severe": 2, "major": 2, "minor": 2, "clean": 2},
            )

    def test_scorer_counts_each_code_by_independent_unit_and_requires_all(self):
        packet_cases = {
            "unit_a_1": {"unit_id": "unit_a"},
            "unit_a_2": {"unit_id": "unit_a"},
            "unit_b_1": {"unit_id": "unit_b"},
            "unit_c_1": {"unit_id": "unit_c"},
        }
        code = "fidelity.semantic_shift"
        gold = {
            "unit_a_1": {
                "findings": {(code, "major", "candidate.paragraphs.0")},
                "stage_verdicts": {},
                "publication_checks": {},
            },
            "unit_a_2": {
                "findings": {(code, "major", "candidate.paragraphs.0")},
                "stage_verdicts": {},
                "publication_checks": {},
            },
            "unit_b_1": {
                "findings": {("completeness.omission", "major", "source.paragraphs.0")},
                "stage_verdicts": {},
                "publication_checks": {},
            },
            "unit_c_1": {
                "findings": set(),
                "stage_verdicts": {},
                "publication_checks": {},
            },
        }
        gold["unit_a_1"]["findings"].add(
            (code, "severe", "candidate.paragraphs.0")
        )
        gold["unit_a_1"]["findings"].add(
            ("fidelity.ruby_reading_loss", "minor", "candidate.paragraphs.0")
        )
        results = {
            "unit_a_1": {
                "status": "reviewed",
                "findings": [
                    {
                        "code": code,
                        "severity": "major",
                        "anchor": "candidate.paragraphs.0",
                    }
                ],
                "stage_verdicts": {},
                "publication_checks": {},
            },
            "unit_a_2": {
                "status": "reviewed",
                "findings": [],
                "stage_verdicts": {},
                "publication_checks": {},
            },
            "unit_b_1": {
                "status": "reviewed",
                "findings": [
                    {
                        "code": "completeness.omission",
                        "severity": "major",
                        "anchor": "source.paragraphs.0",
                    }
                ],
                "stage_verdicts": {},
                "publication_checks": {},
            },
            "unit_c_1": {
                "status": "reviewed",
                "findings": [],
                "stage_verdicts": {},
                "publication_checks": {},
            },
        }
        required_codes = set(FINDING_TARGETS)
        with self.assertRaisesRegex(
            HeldOutEvaluationError,
            "every finding code",
        ):
            _score_units(
                packet_cases,
                gold,
                results,
                {code: 1 for code in required_codes},
                {"severe": 1, "major": 1, "minor": 1, "clean": 1},
            )

        for finding_code in required_codes - {
            "fidelity.semantic_shift",
            "completeness.omission",
        }:
            gold["unit_b_1"]["findings"].add(
                (finding_code, "major", "candidate.paragraphs.0")
            )
        counts = _score_units(
            packet_cases,
            gold,
            results,
            {finding_code: 1 for finding_code in required_codes},
            {"severe": 1, "major": 1, "minor": 1, "clean": 1},
        )
        self.assertEqual(
            counts["finding_code_counts"][code],
            {"detected_units": 0, "eligible_units": 1},
        )
        self.assertEqual(
            counts["finding_code_counts"]["completeness.omission"],
            {"detected_units": 1, "eligible_units": 1},
        )

    def test_contract_smoke_fixture_binds_two_cases_to_one_unit(self):
        fixture_path = (
            Path(__file__).parent
            / "fixtures"
            / "api_l2_held_out_contract_smoke"
            / "held-out.packet.json"
        )
        packet = json.loads(fixture_path.read_text(encoding="utf-8"))
        cases = validate_held_out_packet(packet)

        self.assertEqual(
            set(packet),
            {
                "schema",
                "packet_id",
                "split",
                "unit_definition",
                "generation_manifest",
                "cases",
            },
        )
        self.assertEqual(packet["packet_id"], "api-l2-contract-smoke-not-for-qualification-v2")
        self.assertEqual(packet["split"], "held_out")
        self.assertEqual(set(cases), {"held-b-01", "held-b-02"})
        self.assertEqual(
            {case["unit_id"] for case in cases.values()},
            {"story-contract-smoke-01"},
        )
        self.assertTrue(
            all(
                set(case) == {"id", "unit_id", "source", "candidate"}
                for case in cases.values()
            )
        )
        self.assertEqual(
            canonical_sha256(packet),
            "a74424e0421071afecf541d982438d9d7c1abe6b355b9e7f43dd3c44b3230568",
        )

        requests = build_held_out_reviewer_requests(packet, self.config)
        self.assertEqual(len(requests), 2)
        for request in requests:
            self.assertNotIn("unit_id", request)
            self.assertNotIn("answer_key", request)
            self.assertEqual(
                set(request["case"]),
                {"source", "candidate"},
            )

    def test_packet_v2_contract_smoke_remains_readable(self):
        packet = copy.deepcopy(self.packet)
        packet["schema"] = "translatorai.api-l2-held-out-packet.v2"
        packet["unit_definition"] = "independent_story_premise_cluster_v1"
        for case in packet["cases"]:
            del case["context"]
        units = {}
        for case in packet["cases"]:
            units.setdefault(case["unit_id"], []).append(case)
        packet["generation_manifest"] = {
            "schema": "translatorai.api-l2-held-out-generation-manifest.v1",
            "generator_route": copy.deepcopy(GENERATOR_ROUTE),
            "generator_route_sha256": canonical_sha256(GENERATOR_ROUTE),
            "generator_prompt_sha256": "a" * 64,
            "generator_config_sha256": "b" * 64,
            "units": [
                {
                    "unit_id": unit_id,
                    "premise": f"Distinct synthetic story premise for {unit_id}.",
                    "generation_request_sha256": (
                        hashlib.sha256(unit_id.encode("utf-8")).hexdigest()
                    ),
                    "case_ids": sorted(case["id"] for case in cases),
                    "generated_content_sha256": canonical_sha256(
                        [
                            {
                                "id": case["id"],
                                "source": case["source"],
                            "candidate": case["candidate"],
                            }
                            for case in sorted(cases, key=lambda row: row["id"])
                        ]
                    ),
                }
                for unit_id, cases in sorted(units.items())
            ],
        }

        cases = validate_held_out_packet(packet)

        self.assertEqual(set(cases), {case["id"] for case in packet["cases"]})
        self.assertEqual(
            {
                row["unit_id"]
                for row in packet["generation_manifest"]["units"]
            },
            {case["unit_id"] for case in packet["cases"]},
        )

    def test_packet_v2_cannot_enter_qualification_lock(self):
        packet = copy.deepcopy(self.packet)
        packet["schema"] = "translatorai.api-l2-held-out-packet.v2"
        for case in packet["cases"]:
            del case["context"]
        packet["generation_manifest"]["schema"] = (
            "translatorai.api-l2-held-out-generation-manifest.v1"
        )
        for unit in packet["generation_manifest"]["units"]:
            unit_cases = sorted(
                (
                    case
                    for case in packet["cases"]
                    if case["unit_id"] == unit["unit_id"]
                ),
                key=lambda case: case["id"],
            )
            unit["generated_content_sha256"] = canonical_sha256(
                [
                    {
                        "id": case["id"],
                        "source": case["source"],
                        "candidate": case["candidate"],
                    }
                    for case in unit_cases
                ]
            )

        lock_path = self._path("legacy-results.lock.json")
        legacy_results_path = self._write_json(
            "legacy-reviewer-results.json",
            _results(packet, self.config),
        )
        with self.assertRaisesRegex(
            HeldOutEvaluationError,
            "qualification requires packet v3",
        ):
            lock_held_out_results(
                packet,
                self.config,
                legacy_results_path,
                lock_path,
            )
        self.assertFalse(lock_path.exists())

    def test_packet_v3_rejects_generated_content_digest_drift(self):
        packet = copy.deepcopy(self.packet)
        packet["schema"] = "translatorai.api-l2-held-out-packet.v3"
        packet["unit_definition"] = "independent_story_premise_cluster_v1"
        units = {}
        for case in packet["cases"]:
            units.setdefault(case["unit_id"], []).append(case)
        packet["generation_manifest"] = {
            "schema": "translatorai.api-l2-held-out-generation-manifest.v2",
            "generator_route": copy.deepcopy(GENERATOR_ROUTE),
            "generator_route_sha256": canonical_sha256(GENERATOR_ROUTE),
            "generator_prompt_sha256": "a" * 64,
            "generator_config_sha256": "b" * 64,
            "units": [
                {
                    "unit_id": unit_id,
                    "premise": f"Distinct synthetic story premise for {unit_id}.",
                    "generation_request_sha256": (
                        hashlib.sha256(unit_id.encode("utf-8")).hexdigest()
                    ),
                    "case_ids": sorted(case["id"] for case in cases),
                    "generated_content_sha256": "f" * 64,
                }
                for unit_id, cases in sorted(units.items())
            ],
        }

        with self.assertRaisesRegex(
            HeldOutEvaluationError,
            "generation manifest",
        ):
            validate_held_out_packet(packet)

    def test_packet_rejects_duplicate_nfkc_whitespace_normalized_premises(self):
        packet = copy.deepcopy(self.packet)
        units = packet["generation_manifest"]["units"]
        units[0]["premise"] = "A distinct synthetic story premise."
        units[1]["premise"] = "  ａ   DISTINCT synthetic story premise.  "

        with self.assertRaisesRegex(
            HeldOutEvaluationError,
            "repeats a story premise",
        ):
            validate_held_out_packet(packet)

    def test_scorer_counts_overlapping_cases_once_per_independent_unit(self):
        key_path = self._locked_run()
        evaluation = score_held_out_once(
            self.packet,
            self.config,
            self.results_path,
            self._path("results.lock.json"),
            key_path,
            self._path("."),
        )

        self.assertEqual(evaluation["case_count"], 4)
        self.assertEqual(evaluation["missing_result_count"], 2)
        self.assertEqual(evaluation["abstained_result_count"], 1)
        self.assertEqual(evaluation["mapped_verdict_mismatch_count"], 2)
        self.assertEqual(evaluation["severity_counts"]["severe"], {
            "detected_units": 0,
            "eligible_units": 1,
        })
        self.assertEqual(evaluation["severity_counts"]["major"], {
            "detected_units": 0,
            "eligible_units": 2,
        })
        self.assertEqual(evaluation["severity_counts"]["minor"], {
            "detected_units": 0,
            "eligible_units": 1,
        })
        self.assertEqual(
            set(evaluation["finding_code_counts"]),
            set(FINDING_TARGETS),
        )
        self.assertTrue(
            all(
                counts["eligible_units"] >= 1
                for counts in evaluation["finding_code_counts"].values()
            )
        )
        self.assertEqual(evaluation["clean_case_count"], 1)
        self.assertEqual(evaluation["clean_case_reviewed_count"], 1)
        self.assertEqual(evaluation["clean_case_false_positive_count"], 1)
        report = build_route_qualification_report(evaluation)
        self.assertFalse(report["qualification_claim_allowed"])

        recovered = load_saved_held_out_evaluation(
            self.packet,
            self.config,
            self.results_path,
            self._path("results.lock.json"),
            self._path("."),
        )
        self.assertEqual(recovered, evaluation)

    def test_reviewer_result_request_binding_must_match_before_lock(self):
        bad_results = copy.deepcopy(self.results)
        bad_results[0]["request_sha256"] = "f" * 64
        with self.assertRaises(HeldOutEvaluationError):
            lock_held_out_results(
                self.packet,
                self.config,
                self._write_json("bad-results.json", bad_results),
                self._path("results.lock.json"),
            )
        self.assertFalse(self._path("results.lock.json").exists())

    def test_duplicate_json_result_fields_are_rejected(self):
        duplicate_results = self._path("duplicate-results.json")
        duplicate_results.write_text(
            '[{"case_id":"first","case_id":"second"}]',
            encoding="utf-8",
        )
        with self.assertRaises(HeldOutEvaluationError):
            lock_held_out_results(
                self.packet,
                self.config,
                duplicate_results,
                self._path("results.lock.json"),
            )

    def test_results_lock_is_create_only(self):
        lock_held_out_results(
            self.packet,
            self.config,
            self.results_path,
            self._path("results.lock.json"),
        )
        with self.assertRaisesRegex(HeldOutEvaluationError, "already exists"):
            lock_held_out_results(
                self.packet,
                self.config,
                self.results_path,
                self._path("results.lock.json"),
            )

    def test_development_packet_cannot_enter_held_out_request_builder(self):
        packet = copy.deepcopy(self.packet)
        packet["split"] = "development"
        with self.assertRaises(HeldOutEvaluationError):
            build_held_out_reviewer_requests(packet, self.config)

    def test_reviewer_route_requires_source_and_translation_grants(self):
        config = copy.deepcopy(self.config)
        config["route"]["grant_categories"] = ["book_knowledge"]
        with self.assertRaises(HeldOutEvaluationError):
            build_held_out_reviewer_requests(self.packet, config)

    def test_key_blindness_attestation_requires_literal_true(self):
        self._locked_run()
        key = copy.deepcopy(self.key)
        key["packet_content_sha256"] = canonical_sha256(self.packet)
        key["blind_to_reviewer_results"] = 1
        key_path = self._write_json("bad-attestation.key.json", key)

        with self.assertRaises(HeldOutEvaluationError):
            score_held_out_once(
                self.packet,
                self.config,
                self.results_path,
                self._path("results.lock.json"),
                key_path,
                self._path("."),
            )

    def test_result_artifact_drift_rejects_before_claiming_key_read(self):
        key_path = self._locked_run()
        changed_results = copy.deepcopy(self.results)
        changed_results[0]["status"] = "abstain"

        with self.assertRaises(HeldOutEvaluationError):
            score_held_out_once(
                self.packet,
                self.config,
                self._write_json("changed-results.json", changed_results),
                self._path("results.lock.json"),
                key_path,
                self._path("."),
            )
        self.assertEqual(list(Path(self.temp_dir).glob("*.consumed.json")), [])

    def test_unit_assignment_drift_rejects_before_claiming_evaluation(self):
        key_path = self._locked_run()
        changed_packet = copy.deepcopy(self.packet)
        changed_packet["cases"][0]["unit_id"] = "unit_d"
        with self.assertRaises(HeldOutEvaluationError):
            score_held_out_once(
                changed_packet,
                self.config,
                self.results_path,
                self._path("results.lock.json"),
                key_path,
                self._path("."),
            )
        self.assertEqual(list(Path(self.temp_dir).glob("*.consumed.json")), [])

    def test_missing_results_lock_rejects_without_opening_key(self):
        missing_key_path = self._path("missing.key.json")
        with self.assertRaises(HeldOutEvaluationError):
            score_held_out_once(
                self.packet,
                self.config,
                self.results_path,
                self._path("missing.lock.json"),
                missing_key_path,
                self._path("."),
            )
        self.assertEqual(list(Path(self.temp_dir).glob("*.consumed.json")), [])

    def test_replay_is_rejected_before_reopening_key(self):
        key_path = self._locked_run()
        score_held_out_once(
            self.packet,
            self.config,
            self.results_path,
            self._path("results.lock.json"),
            key_path,
            self._path("."),
        )

        with self.assertRaisesRegex(HeldOutEvaluationError, "already consumed"):
            score_held_out_once(
                self.packet,
                self.config,
                self.results_path,
                self._path("results.lock.json"),
                self._path("missing.key.json"),
                self._path("."),
            )

    def test_concurrent_scorers_allow_only_one_key_read(self):
        key_path = self._locked_run()

        def run_once(_):
            try:
                score_held_out_once(
                    self.packet,
                    self.config,
                    self.results_path,
                    self._path("results.lock.json"),
                    key_path,
                    self._path("."),
                )
                return "scored"
            except HeldOutEvaluationError:
                return "rejected"

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(run_once, range(8)))
        self.assertEqual(outcomes.count("scored"), 1)
        self.assertEqual(outcomes.count("rejected"), 7)

    def test_cross_process_scorers_allow_only_one_consumption(self):
        key_path = self._locked_run()
        args = (
            self.packet,
            self.config,
            str(self.results_path),
            str(self._path("results.lock.json")),
            str(key_path),
            str(self._path(".")),
        )
        with ProcessPoolExecutor(max_workers=4) as pool:
            outcomes = list(pool.map(_score_process, [args] * 4))
        self.assertEqual(outcomes.count("scored"), 1)
        self.assertEqual(outcomes.count("rejected"), 3)

    def test_failure_after_one_shot_claim_stays_consumed_on_recovery(self):
        self._locked_run()
        broken_key_path = self._write_json("broken.key.json", {"split": "held_out"})

        with self.assertRaises(HeldOutEvaluationError):
            score_held_out_once(
                self.packet,
                self.config,
                self.results_path,
                self._path("results.lock.json"),
                broken_key_path,
                self._path("."),
            )
        self.assertEqual(len(list(Path(self.temp_dir).glob("*.consumed.json"))), 1)

        valid_key = copy.deepcopy(self.key)
        valid_key["packet_content_sha256"] = canonical_sha256(self.packet)
        valid_key_path = self._write_json("recovered.key.json", valid_key)
        with self.assertRaisesRegex(HeldOutEvaluationError, "already consumed"):
            score_held_out_once(
                self.packet,
                self.config,
                self.results_path,
                self._path("results.lock.json"),
                valid_key_path,
                self._path("."),
            )

    def test_process_crash_after_claim_keeps_recovery_fail_closed(self):
        key_path = self._locked_run()
        args = (
            self.packet,
            self.config,
            str(self.results_path),
            str(self._path("results.lock.json")),
            str(key_path),
            str(self._path(".")),
        )
        process = multiprocessing.get_context("spawn").Process(
            target=_crash_before_key_read,
            args=(args,),
        )
        process.start()
        process.join(30)
        if process.is_alive():
            process.terminate()
            process.join()
            self.fail("scorer child did not reach the crash point")
        self.assertEqual(process.exitcode, 73)

        consumed_records = list(Path(self.temp_dir).glob("*.consumed.json"))
        self.assertEqual(len(consumed_records), 1)
        consumed = json.loads(consumed_records[0].read_text(encoding="utf-8"))
        self.assertEqual(
            consumed["schema"],
            "translatorai.api-l2-consumption.v1",
        )

        with self.assertRaisesRegex(HeldOutEvaluationError, "already consumed"):
            score_held_out_once(
                self.packet,
                self.config,
                self.results_path,
                self._path("results.lock.json"),
                key_path,
                self._path("."),
            )

    def test_process_crash_after_result_write_recovers_without_key(self):
        key_path = self._locked_run()
        args = (
            self.packet,
            self.config,
            str(self.results_path),
            str(self._path("results.lock.json")),
            str(key_path),
            str(self._path(".")),
        )
        process = multiprocessing.get_context("spawn").Process(
            target=_crash_after_evaluation_write,
            args=(args,),
        )
        process.start()
        process.join(30)
        if process.is_alive():
            process.terminate()
            process.join()
            self.fail("scorer child did not reach the result-write crash point")
        self.assertEqual(process.exitcode, 75)

        recovered = load_saved_held_out_evaluation(
            self.packet,
            self.config,
            self.results_path,
            self._path("results.lock.json"),
            self._path("."),
        )
        self.assertEqual(
            recovered["schema"],
            "translatorai.api-l2-held-out-evaluation.v3",
        )
        self.assertEqual(recovered["case_count"], 4)


def _crash_before_key_read(args):
    import api_l2_held_out

    original_read_json = api_l2_held_out._read_json

    def exit_after_claim(path, label):
        if label == "Held-out answer key":
            os._exit(73)
        return original_read_json(path, label)

    api_l2_held_out._read_json = exit_after_claim
    api_l2_held_out.score_held_out_once(*args)
    os._exit(74)


def _crash_after_evaluation_write(args):
    import api_l2_held_out

    original_create_exclusive_json = api_l2_held_out._create_exclusive_json

    def exit_after_evaluation_write(path, value, label, **kwargs):
        original_create_exclusive_json(path, value, label, **kwargs)
        if label == "Held-out evaluation result":
            os._exit(75)

    api_l2_held_out._create_exclusive_json = exit_after_evaluation_write
    api_l2_held_out.score_held_out_once(*args)
    os._exit(76)


def _score_process(args):
    try:
        score_held_out_once(*args)
        return "scored"
    except HeldOutEvaluationError:
        return "rejected"


if __name__ == "__main__":
    unittest.main()
