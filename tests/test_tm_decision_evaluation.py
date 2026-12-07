import copy
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from scripts.evaluate_tm_decision import main
import translator_cli
from tm_decision_evaluation import (
    DATASET_SCHEMA,
    DATASET_SCHEMA_WITH_CACHED_USAGE,
    REPORT_SCHEMA,
    REPORT_SCHEMA_WITH_CACHED_USAGE,
    REPORT_SCHEMA_WITH_CACHED_USAGE_AND_HUMAN_LABELS,
    REPORT_SCHEMA_WITH_CACHED_USAGE_AND_HUMAN_LABELS_AND_QUERY_GROUPS,
    REPORT_SCHEMA_WITH_CACHED_USAGE_AND_QUERY_GROUPS,
    REPORT_SCHEMA_WITH_HUMAN_SCORE_LABELS,
    REPORT_SCHEMA_WITH_HUMAN_LABELS_AND_QUERY_GROUPS,
    REPORT_SCHEMA_WITH_QUERY_GROUPS,
    evaluate_dataset,
    evaluate_development_policy_sweep,
    reject_duplicate_json_keys,
    validate_dataset,
)
from tm_reusability_rubric import (
    TM_REUSABILITY_SCORE_LABEL_SCHEMA,
    TM_REUSABILITY_SCORE_POLICY_ID,
)
from tm_evaluation_statistics import QUERY_GROUP_SCHEMA


def _record(
    split,
    query_id,
    candidate_ids,
    cosine_order,
    decision_order,
    decision_status,
    decision_scores,
    judgments,
    request_count,
    latency_ms,
    reported_cost,
    provider_input_tokens=None,
    choice_status=None,
    choice_order=None,
    choice_probabilities=None,
    choice_none_probability=None,
    choice_confidence=None,
    score_status=None,
    score_order=None,
    score_values=None,
):
    if score_status is None:
        score_status = "valid" if request_count else "not_requested"
    if score_status == "valid" and score_values is None:
        score_values = {
            candidate_ids[0]: {
                "score": 4.0,
                "probabilities": [0.0, 0.0, 0.0, 0.0, 1.0],
                "confidence": 0.71,
            },
            candidate_ids[1]: {
                "score": 1.0,
                "probabilities": [0.0, 1.0, 0.0, 0.0, 0.0],
                "confidence": 0.36,
            },
        }
        score_order = list(candidate_ids)
    return {
        "split": split,
        "query_id": query_id,
        "candidate_ids": candidate_ids,
        "cosine_order": cosine_order,
        "decision_order": decision_order,
        "decision_status": decision_status,
        "decision_scores": decision_scores,
        "choice_status": choice_status
        or ("not_requested" if request_count == 0 else "invalid_response"),
        "choice_order": choice_order,
        "choice_probabilities": choice_probabilities,
        "choice_none_probability": choice_none_probability,
        "choice_confidence": choice_confidence,
        "score_status": score_status,
        "score_order": score_order,
        "score_values": score_values,
        "judgments": judgments,
        "request_count": request_count,
        "latency_ms": latency_ms,
        "provider_input_tokens": provider_input_tokens,
        "reported_cost": reported_cost,
    }


def _dataset():
    return {
        "schema": DATASET_SCHEMA,
        "experiment": {
            "dataset_id": "tm-gold-v5",
            "decision_model_id": "gemini-decision-1",
            "decision_policy_id": "noul-rel-fidelity-0.8-0.15-v1",
            "choice_policy_id": "choice-noul-gated-0.8-0.15-v1",
            "score_policy_id": "tm-reusability-score-0-4-v1",
            "cosine_index_id": "tm-embedding-v1",
            "minimum_useful_score": 0.8,
            "minimum_score_margin": 0.15,
        },
        "records": [
            _record(
                "development",
                "q-dev-1",
                ["a", "b"],
                ["a", "b"],
                ["b", "a"],
                "promoted",
                {
                    "a": {
                        "relevance_yes_probability": 0.6,
                        "relevance_confidence": 0.6,
                        "translation_faithful_yes_probability": 0.7,
                        "translation_faithful_confidence": 0.7,
                    },
                    "b": {
                        "relevance_yes_probability": 0.9,
                        "relevance_confidence": 0.9,
                        "translation_faithful_yes_probability": 0.92,
                        "translation_faithful_confidence": 0.92,
                    },
                },
                {
                    "a": {"relevant": True, "translation_faithful": False},
                    "b": {"relevant": True, "translation_faithful": True},
                },
                1,
                8.5,
                {"amount": 0.001, "currency": "USD"},
                provider_input_tokens=120,
                choice_status="promoted",
                choice_order=["b", "a"],
                choice_probabilities={"a": 0.04, "b": 0.92},
                choice_none_probability=0.04,
                choice_confidence=0.92,
                score_order=["b", "a"],
                score_values={
                    "a": {
                        "score": 1.0,
                        "probabilities": [0.0, 1.0, 0.0, 0.0, 0.0],
                        "confidence": 1.0,
                    },
                    "b": {
                        "score": 4.0,
                        "probabilities": [0.0, 0.0, 0.0, 0.0, 1.0],
                        "confidence": 1.0,
                    },
                },
            ),
            _record(
                "development",
                "q-dev-2",
                ["c", "d"],
                ["c", "d"],
                None,
                "uncertain",
                {
                    "c": {
                        "relevance_yes_probability": 0.9,
                        "relevance_confidence": 0.9,
                        "translation_faithful_yes_probability": 0.9,
                        "translation_faithful_confidence": 0.9,
                    },
                    "d": {
                        "relevance_yes_probability": 0.88,
                        "relevance_confidence": 0.88,
                        "translation_faithful_yes_probability": 0.88,
                        "translation_faithful_confidence": 0.88,
                    },
                },
                {
                    "c": {"relevant": True, "translation_faithful": True},
                    "d": {"relevant": False, "translation_faithful": True},
                },
                1,
                11.5,
                {"amount": 0.002, "currency": "USD"},
                choice_status="no_usable_candidate",
                choice_order=[],
                choice_probabilities={"c": 0.05, "d": 0.05},
                choice_none_probability=0.9,
                choice_confidence=0.9,
            ),
            _record(
                "held_out",
                "q-test-1",
                ["e", "f"],
                ["e", "f"],
                ["f", "e"],
                "promoted",
                {
                    "e": {
                        "relevance_yes_probability": 0.8,
                        "relevance_confidence": 0.8,
                        "translation_faithful_yes_probability": 0.8,
                        "translation_faithful_confidence": 0.8,
                    },
                    "f": {
                        "relevance_yes_probability": 0.99,
                        "relevance_confidence": 0.99,
                        "translation_faithful_yes_probability": 0.99,
                        "translation_faithful_confidence": 0.99,
                    },
                },
                {
                    "e": {"relevant": True, "translation_faithful": True},
                    "f": {"relevant": False, "translation_faithful": True},
                },
                1,
                20,
                {"amount": 0.003, "currency": "USD"},
                choice_status="promoted",
                choice_order=["f", "e"],
                choice_probabilities={"e": 0.04, "f": 0.92},
                choice_none_probability=0.04,
                choice_confidence=0.92,
            ),
            _record(
                "held_out",
                "q-test-2",
                ["g", "h"],
                ["g", "h"],
                None,
                "not_requested",
                None,
                {
                    "g": {"relevant": False, "translation_faithful": False},
                    "h": {"relevant": False, "translation_faithful": False},
                },
                0,
                None,
                None,
            ),
        ],
    }


def _dataset_with_cached_usage():
    dataset = _dataset()
    dataset["schema"] = DATASET_SCHEMA_WITH_CACHED_USAGE
    cached_tokens = (47, 5, 8, None)
    for record, cached_count in zip(dataset["records"], cached_tokens):
        record["provider_cached_input_tokens"] = cached_count
    return dataset


def _human_score_labels(dataset, *, split="development", ratings=None):
    selected = [record for record in dataset["records"] if record["split"] == split]
    if ratings is None:
        ratings = {}
    candidate_count = sum(len(record["candidate_ids"]) for record in selected)
    return {
        "schema": TM_REUSABILITY_SCORE_LABEL_SCHEMA,
        "experiment": {
            "dataset_id": dataset["experiment"]["dataset_id"],
            "cosine_index_id": dataset["experiment"]["cosine_index_id"],
        },
        "split": split,
        "labels_reviewed": True,
        "labeling_protocol_id": "manual-score-review-v1",
        "score_policy_id": TM_REUSABILITY_SCORE_POLICY_ID,
        "label_review_receipt": {
            "schema": "translatorai.tm-decision-label-review.v1",
            "reviewer_label": "reviewer-01",
            "reviewed_at_utc": "2026-11-25T00:00:00Z",
            "worksheet_sha256": "a" * 64,
            "judgment_count": candidate_count,
        },
        "records": [
            {
                "query_id": record["query_id"],
                "candidate_ids": list(record["candidate_ids"]),
                "judgments": {
                    candidate_id: {
                        **record["judgments"][candidate_id],
                        "reusability_score": ratings.get(
                            record["query_id"],
                            {},
                        ).get(candidate_id, 0),
                    }
                    for candidate_id in record["candidate_ids"]
                },
            }
            for record in selected
        ],
    }


def _query_groups(dataset):
    return {
        "schema": QUERY_GROUP_SCHEMA,
        "experiment": {
            "dataset_id": dataset["experiment"]["dataset_id"],
            "grouping_policy_id": "chapter-v1",
        },
        "records": [
            {
                "split": record["split"],
                "query_id": record["query_id"],
                "group_id": (
                    "chapter-dev-a"
                    if record["query_id"] == "q-dev-1"
                    else "chapter-dev-b"
                    if record["split"] == "development"
                    else "chapter-held-out"
                ),
            }
            for record in dataset["records"]
        ],
    }


class TranslationMemoryDecisionEvaluationTests(unittest.TestCase):
    def test_reports_development_only_by_default_without_identifiers(self):
        report = evaluate_dataset(_dataset())

        self.assertEqual(report["schema"], REPORT_SCHEMA)
        self.assertEqual(report["evaluation_scope"], "development_only")
        self.assertEqual(
            report["experiment"]["decision_model_id"],
            "gemini-decision-1",
        )
        self.assertEqual(set(report["splits"]), {"development"})
        development = report["splits"]["development"]
        self.assertEqual(development["query_count"], 2)
        self.assertEqual(
            development["rankings"]["usable"]["cosine"]["top1_accuracy"],
            0.5,
        )
        self.assertEqual(
            development["rankings"]["usable"]["decision"]["top1_accuracy"],
            1.0,
        )
        self.assertEqual(development["usable_top1_accuracy_delta"], 0.5)
        self.assertEqual(
            development["rankings"]["usable"]["choice"]["top1_accuracy"],
            0.5,
        )
        self.assertEqual(development["choice_usable_top1_accuracy_delta"], 0.0)
        self.assertEqual(
            development["rankings"]["usable"]["score"]["top1_accuracy"],
            1.0,
        )
        self.assertEqual(development["score_usable_top1_accuracy_delta"], 0.5)
        self.assertEqual(
            development["score_usable_probability_brier_score"],
            0.0,
        )
        self.assertEqual(
            development["score_usable_probability_observation_count"],
            4,
        )
        self.assertEqual(
            development["requests"]["choice_no_usable_candidate_count"],
            1,
        )
        self.assertEqual(development["promotions"]["beneficial_count"], 1)
        self.assertEqual(
            development["requests"]["fallback_query_count"],
            1,
        )
        self.assertEqual(development["requests"]["total_count"], 2)
        self.assertEqual(development["requests"]["mean_latency_ms"], 10)
        self.assertEqual(development["requests"]["p50_latency_ms"], 10)
        self.assertEqual(development["requests"]["p95_latency_ms"], 11.35)
        self.assertEqual(
            development["requests"]["reported_cost_totals"],
            {"USD": 0.003},
        )
        self.assertEqual(
            development["requests"]["provider_input_token_total"],
            120,
        )
        self.assertEqual(
            development["requests"]["provider_input_token_observation_count"],
            1,
        )
        self.assertFalse(
            development["requests"]["provider_input_tokens_complete"]
        )
        self.assertTrue(
            development["requests"]["reported_cost_complete"]
        )

        self.assertNotIn("held_out", json.dumps(report))
        self.assertNotIn("q-dev-1", json.dumps(report))
        self.assertNotIn("candidate_ids", json.dumps(report))

    def test_optional_cluster_bootstrap_is_split_scoped_and_content_free(self):
        dataset = _dataset()
        report = evaluate_dataset(
            dataset,
            query_groups=_query_groups(dataset),
            bootstrap_resamples=500,
            bootstrap_seed=13,
        )
        development = report["splits"]["development"]["cluster_bootstrap"]

        self.assertEqual(report["schema"], REPORT_SCHEMA_WITH_QUERY_GROUPS)
        self.assertEqual(report["evaluation_scope"], "development_only")
        self.assertEqual(
            development["metrics"]["noul_vs_cosine_usable_top1_delta"][
                "estimate"
            ],
            0.5,
        )
        self.assertEqual(
            development["metrics"]["decision_request_latency_ms"]["query_count"],
            2,
        )
        self.assertNotIn("q-dev", json.dumps(report))
        self.assertNotIn("q-test", json.dumps(report))
        self.assertNotIn("chapter-", json.dumps(report))
        self.assertNotIn("held_out", json.dumps(report))

    def test_cluster_bootstrap_and_human_labels_use_combined_report_schema(self):
        dataset = _dataset()
        dataset["records"] = [dataset["records"][0]]
        report = evaluate_dataset(
            dataset,
            query_groups=_query_groups(dataset),
            human_score_labels=_human_score_labels(
                dataset,
                ratings={"q-dev-1": {"a": 1, "b": 4}},
            ),
        )

        self.assertEqual(
            report["schema"],
            REPORT_SCHEMA_WITH_HUMAN_LABELS_AND_QUERY_GROUPS,
        )

    def test_cluster_bootstrap_rejects_groups_shared_across_splits(self):
        dataset = _dataset()
        groups = _query_groups(dataset)
        groups["records"][-1]["group_id"] = groups["records"][0]["group_id"]

        with self.assertRaisesRegex(ValueError, "cannot cross"):
            evaluate_dataset(dataset, query_groups=groups)

    def test_reports_held_out_only_when_explicitly_selected(self):
        report = evaluate_dataset(_dataset(), split="held_out")

        self.assertEqual(report["evaluation_scope"], "held_out_only")
        self.assertEqual(set(report["splits"]), {"held_out"})
        held_out = report["splits"]["held_out"]
        self.assertEqual(held_out["promotions"]["harmful_count"], 1)
        self.assertEqual(
            held_out["promotions"]["harmful_rate_of_changed_top1"],
            1.0,
        )
        self.assertNotIn("q-test-1", json.dumps(report))
        self.assertNotIn("candidate_ids", json.dumps(report))

    def test_latency_percentiles_are_null_without_observations(self):
        dataset = _dataset()
        dataset["records"] = [dataset["records"][1]]
        dataset["records"][0]["latency_ms"] = None

        requests = evaluate_dataset(dataset)["splits"]["development"]["requests"]

        self.assertIsNone(requests["mean_latency_ms"])
        self.assertIsNone(requests["p50_latency_ms"])
        self.assertIsNone(requests["p95_latency_ms"])
        self.assertEqual(requests["latency_observation_count"], 0)

    def test_large_finite_latency_values_keep_report_json_finite(self):
        dataset = _dataset()
        for record in dataset["records"][:2]:
            record["latency_ms"] = 1e308

        report = evaluate_dataset(dataset)
        requests = report["splits"]["development"]["requests"]

        self.assertEqual(requests["mean_latency_ms"], 1e308)
        self.assertEqual(requests["p50_latency_ms"], 1e308)
        self.assertEqual(requests["p95_latency_ms"], 1e308)
        json.dumps(report, allow_nan=False)

    def test_rejects_unknown_evaluation_split(self):
        with self.assertRaisesRegex(ValueError, "Evaluation split"):
            evaluate_dataset(_dataset(), split="both")

    def test_reports_partial_cost_without_marking_it_complete(self):
        dataset = _dataset()
        dataset["records"][1]["reported_cost"] = None

        requests = evaluate_dataset(dataset)["splits"]["development"]["requests"]

        self.assertFalse(requests["reported_cost_complete"])
        self.assertEqual(requests["cost_observation_count"], 1)
        self.assertEqual(requests["reported_cost_totals"], {"USD": 0.001})

    def test_reports_complete_provider_input_token_usage(self):
        dataset = _dataset()
        dataset["records"][1]["provider_input_tokens"] = 80

        requests = evaluate_dataset(dataset)["splits"]["development"]["requests"]

        self.assertTrue(requests["provider_input_tokens_complete"])
        self.assertEqual(requests["provider_input_token_total"], 200)
        self.assertEqual(
            requests["provider_input_token_observation_count"],
            2,
        )

    def test_v6_reports_cached_input_token_usage_without_cost_inference(self):
        dataset = _dataset_with_cached_usage()
        dataset["records"][1]["provider_input_tokens"] = 80

        report = evaluate_dataset(dataset)
        requests = report["splits"]["development"]["requests"]

        self.assertEqual(report["schema"], REPORT_SCHEMA_WITH_CACHED_USAGE)
        self.assertTrue(requests["provider_cached_input_tokens_complete"])
        self.assertEqual(requests["provider_cached_input_token_total"], 52)
        self.assertEqual(
            requests["provider_cached_input_token_observation_count"],
            2,
        )
        self.assertNotIn("cached_input_cost", json.dumps(report))
        self.assertNotIn("provider_cached_input_tokens", requests)

    def test_v6_cached_token_coverage_is_explicit_and_v5_stays_compatible(self):
        dataset = _dataset_with_cached_usage()
        dataset["records"][1]["provider_cached_input_tokens"] = None
        requests = evaluate_dataset(dataset)["splits"]["development"]["requests"]

        self.assertFalse(requests["provider_cached_input_tokens_complete"])
        self.assertEqual(requests["provider_cached_input_token_total"], 47)
        self.assertEqual(
            requests["provider_cached_input_token_observation_count"],
            1,
        )

        legacy_report = evaluate_dataset(_dataset())
        legacy_requests = legacy_report["splits"]["development"]["requests"]
        self.assertEqual(legacy_report["schema"], REPORT_SCHEMA)
        self.assertNotIn(
            "provider_cached_input_tokens_complete",
            legacy_requests,
        )

    def test_v6_report_schema_versions_include_optional_sidecars(self):
        dataset = _dataset_with_cached_usage()
        dataset["records"] = [dataset["records"][0]]
        score_labels = _human_score_labels(
            dataset,
            ratings={"q-dev-1": {"a": 1, "b": 4}},
        )
        query_groups = _query_groups(dataset)

        self.assertEqual(
            evaluate_dataset(dataset)["schema"],
            REPORT_SCHEMA_WITH_CACHED_USAGE,
        )
        self.assertEqual(
            evaluate_dataset(dataset, human_score_labels=score_labels)["schema"],
            REPORT_SCHEMA_WITH_CACHED_USAGE_AND_HUMAN_LABELS,
        )
        self.assertEqual(
            evaluate_dataset(dataset, query_groups=query_groups)["schema"],
            REPORT_SCHEMA_WITH_CACHED_USAGE_AND_QUERY_GROUPS,
        )
        report = evaluate_dataset(
            dataset,
            query_groups=query_groups,
            human_score_labels=score_labels,
        )
        self.assertEqual(
            report["schema"],
            REPORT_SCHEMA_WITH_CACHED_USAGE_AND_HUMAN_LABELS_AND_QUERY_GROUPS,
        )

    def test_rejects_invalid_v6_cached_input_token_counts(self):
        for invalid in (True, -1, 1.5, "7", 2**63, 121):
            dataset = _dataset_with_cached_usage()
            dataset["records"][0]["provider_cached_input_tokens"] = invalid
            with self.subTest(value=invalid):
                with self.assertRaisesRegex(
                    ValueError,
                    "provider_cached_input_tokens",
                ):
                    validate_dataset(dataset)

        dataset = _dataset_with_cached_usage()
        dataset["records"][3]["provider_cached_input_tokens"] = 1
        with self.assertRaisesRegex(ValueError, "without a request"):
            validate_dataset(dataset)

    def test_rejects_invalid_provider_input_token_counts(self):
        for invalid in (True, -1, 1.5, "12", 2**63):
            dataset = _dataset()
            dataset["records"][0]["provider_input_tokens"] = invalid
            with self.subTest(value=invalid):
                with self.assertRaisesRegex(
                    ValueError,
                    "provider_input_tokens",
                ):
                    validate_dataset(dataset)

        dataset = _dataset()
        dataset["records"][3]["provider_input_tokens"] = 0
        with self.assertRaisesRegex(ValueError, "without a request"):
            validate_dataset(dataset)

    def test_rejects_duplicate_query_ids_and_incomplete_rankings(self):
        dataset = _dataset()
        dataset["records"][1]["query_id"] = dataset["records"][0]["query_id"]
        with self.assertRaisesRegex(ValueError, "repeats a query_id"):
            validate_dataset(dataset)

        dataset = _dataset()
        dataset["records"][0]["decision_order"] = ["a", "a"]
        with self.assertRaisesRegex(ValueError, "rank every candidate"):
            validate_dataset(dataset)

    def test_accepts_each_split_before_the_other_exists(self):
        for split in ("development", "held_out"):
            with self.subTest(split=split):
                dataset = _dataset()
                dataset["records"] = [
                    record
                    for record in dataset["records"]
                    if record["split"] == split
                ]
                self.assertEqual(
                    {record["split"] for record in validate_dataset(dataset)},
                    {split},
                )
                report = evaluate_dataset(dataset, split=split)
                self.assertEqual(set(report["splits"]), {split})

    def test_rejects_reporting_a_split_absent_from_the_dataset(self):
        dataset = _dataset()
        dataset["records"] = [
            record
            for record in dataset["records"]
            if record["split"] == "held_out"
        ]
        with self.assertRaisesRegex(ValueError, "no development records"):
            evaluate_dataset(dataset)
        with self.assertRaisesRegex(ValueError, "requires development"):
            evaluate_development_policy_sweep(
                dataset,
                [{"minimum_useful_score": 0.8, "minimum_score_margin": 0.15}],
            )

    def test_rejects_text_fields_and_unhashable_split_values(self):
        dataset = _dataset()
        dataset["records"][0]["source_text"] = "raw content"
        with self.assertRaisesRegex(ValueError, "invalid fields"):
            validate_dataset(dataset)

        dataset = _dataset()
        dataset["records"][0]["split"] = []
        with self.assertRaisesRegex(ValueError, "unsupported split"):
            validate_dataset(dataset)

    def test_rejects_non_boolean_judgments_and_non_finite_metrics(self):
        dataset = _dataset()
        dataset["records"][0]["judgments"]["a"]["relevant"] = 1
        with self.assertRaisesRegex(ValueError, "boolean"):
            validate_dataset(dataset)

        dataset = _dataset()
        dataset["records"][0]["latency_ms"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite non-negative"):
            validate_dataset(dataset)

    def test_human_score_labels_calibrate_ordinal_score_and_rankings(self):
        dataset = _dataset()
        dataset["records"] = [dataset["records"][0]]
        labels = _human_score_labels(
            dataset,
            ratings={"q-dev-1": {"a": 1, "b": 4}},
        )

        report = evaluate_dataset(dataset, human_score_labels=labels)
        development = report["splits"]["development"]
        human_reusability = development["human_reusability"]

        self.assertEqual(
            report["schema"],
            REPORT_SCHEMA_WITH_HUMAN_SCORE_LABELS,
        )
        self.assertEqual(human_reusability["candidate_label_count"], 2)
        self.assertEqual(
            human_reusability["binary_usable_threshold_3_agreement_rate"],
            1.0,
        )
        self.assertEqual(
            human_reusability["score_calibration"][
                "expected_score_mean_absolute_error"
            ],
            0.0,
        )
        self.assertEqual(
            human_reusability["score_calibration"][
                "most_probable_level_accuracy"
            ],
            1.0,
        )
        self.assertEqual(
            human_reusability["score_calibration"]["multiclass_brier_score"],
            0.0,
        )
        self.assertEqual(
            human_reusability["ranking"]["score"]["ndcg_at_8"],
            1.0,
        )
        self.assertLess(
            human_reusability["ranking"]["cosine"]["ndcg_at_8"],
            1.0,
        )
        self.assertNotIn("q-dev-1", json.dumps(report))
        self.assertNotIn('"a"', json.dumps(report))

    def test_rejects_human_score_labels_that_do_not_match_captured_gold(self):
        dataset = _dataset()
        dataset["records"] = [dataset["records"][0]]
        labels = _human_score_labels(
            dataset,
            ratings={"q-dev-1": {"a": 1, "b": 4}},
        )
        labels["records"][0]["judgments"]["a"]["relevant"] = False

        with self.assertRaisesRegex(ValueError, "disagree with captured judgments"):
            evaluate_dataset(dataset, human_score_labels=labels)

        labels = _human_score_labels(
            dataset,
            ratings={"q-dev-1": {"a": 1, "b": 4}},
        )
        labels["records"][0]["judgments"]["a"]["reusability_score"] = True
        with self.assertRaisesRegex(ValueError, "integers from 0 to 4"):
            evaluate_dataset(dataset, human_score_labels=labels)

    def test_rejects_boolean_request_counts_and_duplicate_candidate_ids(self):
        dataset = _dataset()
        dataset["records"][0]["request_count"] = True
        with self.assertRaisesRegex(ValueError, "0 or 1"):
            validate_dataset(dataset)

        dataset = _dataset()
        dataset["records"][0]["candidate_ids"] = ["a", "a"]
        with self.assertRaisesRegex(ValueError, "repeats a candidate ID"):
            validate_dataset(dataset)

    def test_rejects_decision_order_that_disagrees_with_captured_scores(self):
        dataset = _dataset()
        dataset["records"][0]["decision_order"] = ["a", "b"]

        with self.assertRaisesRegex(ValueError, "does not match its scores"):
            validate_dataset(dataset)

    def test_rejects_noul_confidence_that_disagrees_with_its_probability(self):
        dataset = _dataset()
        dataset["records"][0]["decision_scores"]["b"][
            "relevance_confidence"
        ] = 0.92

        with self.assertRaisesRegex(ValueError, "Noul confidence"):
            validate_dataset(dataset)

    def test_rejects_noul_probabilities_outside_api_range(self):
        for probability in (0.0, 1.0):
            dataset = _dataset()
            dataset["records"][0]["decision_scores"]["b"][
                "relevance_yes_probability"
            ] = probability
            dataset["records"][0]["decision_scores"]["b"][
                "relevance_confidence"
            ] = 1.0
            with self.subTest(probability=probability):
                with self.assertRaisesRegex(
                    ValueError, "Noul probabilities must be between 0.01 and 0.99"
                ):
                    validate_dataset(dataset)

    def test_rejects_choice_probabilities_and_confidence_that_disagree(self):
        dataset = _dataset()
        dataset["records"][0]["choice_none_probability"] = 0.1
        with self.assertRaisesRegex(ValueError, "sum to one"):
            validate_dataset(dataset)

        dataset = _dataset()
        dataset["records"][0]["choice_confidence"] = 0.8
        with self.assertRaisesRegex(ValueError, "does not match its probabilities"):
            validate_dataset(dataset)

    def test_rejects_score_order_and_weighted_probability_mismatch(self):
        dataset = _dataset()
        dataset["records"][0]["score_order"] = ["a", "b"]
        with self.assertRaisesRegex(ValueError, "score_order does not match"):
            validate_dataset(dataset)

        dataset = _dataset()
        dataset["records"][0]["score_values"]["b"]["score"] = 3.5
        with self.assertRaisesRegex(ValueError, "weighted score is inconsistent"):
            validate_dataset(dataset)

    def test_policy_sweep_reports_development_only_replayed_metrics(self):
        report = evaluate_development_policy_sweep(
            _dataset(),
            [
                {
                    "minimum_useful_score": 0.8,
                    "minimum_score_margin": 0.15,
                },
                {
                    "minimum_useful_score": 0.95,
                    "minimum_score_margin": 0.15,
                },
            ],
        )

        self.assertEqual(report["evaluation_scope"], "development_only")
        self.assertEqual(
            report["evaluation_mode"],
            "offline_replay_of_captured_scores",
        )
        self.assertNotIn("held_out", report)
        self.assertEqual(len(report["development_policies"]), 2)
        self.assertEqual(
            report["development_policies"][0]["metrics"][
                "rankings"
            ]["usable"]["decision"]["top1_accuracy"],
            1.0,
        )
        self.assertEqual(
            report["development_policies"][1]["metrics"][
                "rankings"
            ]["usable"]["decision"]["top1_accuracy"],
            0.5,
        )
        self.assertNotIn("q-dev-1", json.dumps(report))

    def test_policy_sweep_includes_only_development_cluster_intervals(self):
        dataset = _dataset()
        report = evaluate_development_policy_sweep(
            dataset,
            [
                {
                    "minimum_useful_score": 0.8,
                    "minimum_score_margin": 0.15,
                }
            ],
            query_groups=_query_groups(dataset),
            bootstrap_resamples=100,
            bootstrap_seed=11,
        )

        metrics = report["development_policies"][0]["metrics"]
        self.assertEqual(
            metrics["cluster_bootstrap"]["metrics"][
                "noul_vs_cosine_usable_top1_delta"
            ]["estimate"],
            0.5,
        )
        self.assertNotIn("held_out", json.dumps(report))

    def test_duplicate_json_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON field"):
            json.loads(
                '{"schema":"one","schema":"two"}',
                object_pairs_hook=reject_duplicate_json_keys,
            )

    def test_cli_evaluates_single_split_files_before_other_split_exists(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset_path = Path(temporary_directory) / "dataset.json"
            for split, arguments in (
                ("development", []),
                ("held_out", ["--split", "held_out"]),
            ):
                with self.subTest(split=split):
                    dataset = copy.deepcopy(_dataset())
                    dataset["records"] = [
                        record
                        for record in dataset["records"]
                        if record["split"] == split
                    ]
                    dataset_path.write_text(
                        json.dumps(dataset),
                        encoding="utf-8",
                    )
                    stdout = StringIO()
                    stderr = StringIO()
                    with redirect_stdout(stdout), redirect_stderr(stderr):
                        result = main([os.fspath(dataset_path), *arguments])
                    self.assertEqual(result, 0)
                    self.assertEqual(stderr.getvalue(), "")
                    report = json.loads(stdout.getvalue())
                    self.assertEqual(
                        report["evaluation_scope"],
                        f"{split}_only",
                    )
                    self.assertEqual(set(report["splits"]), {split})

    def test_cli_loads_content_free_query_group_sidecar(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = _dataset()
            dataset_path = Path(temporary_directory) / "dataset.json"
            groups_path = Path(temporary_directory) / "query-groups.json"
            dataset_path.write_text(json.dumps(dataset), encoding="utf-8")
            groups_path.write_text(
                json.dumps(_query_groups(dataset)),
                encoding="utf-8",
            )
            stdout = StringIO()
            stderr = StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = main(
                    [
                        os.fspath(dataset_path),
                        "--query-groups",
                        os.fspath(groups_path),
                        "--bootstrap-resamples",
                        "100",
                        "--bootstrap-seed",
                        "17",
                    ]
                )

            self.assertEqual(result, 0)
            self.assertEqual(stderr.getvalue(), "")
            report = json.loads(stdout.getvalue())
            self.assertEqual(report["schema"], REPORT_SCHEMA_WITH_QUERY_GROUPS)
            self.assertNotIn("q-dev", stdout.getvalue())
            self.assertNotIn("chapter-", stdout.getvalue())

    def test_cli_accepts_human_score_label_sidecar(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = copy.deepcopy(_dataset())
            dataset["records"] = [dataset["records"][0]]
            dataset_path = Path(temporary_directory) / "dataset.json"
            labels_path = Path(temporary_directory) / "human-scores.json"
            dataset_path.write_text(json.dumps(dataset), encoding="utf-8")
            labels_path.write_text(
                json.dumps(
                    _human_score_labels(
                        dataset,
                        ratings={"q-dev-1": {"a": 1, "b": 4}},
                    )
                ),
                encoding="utf-8",
            )
            stdout = StringIO()
            stderr = StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = main(
                    [
                        os.fspath(dataset_path),
                        "--human-score-labels",
                        os.fspath(labels_path),
                    ]
                )

            self.assertEqual(result, 0)
            self.assertEqual(stderr.getvalue(), "")
            report = json.loads(stdout.getvalue())
            self.assertEqual(
                report["schema"],
                REPORT_SCHEMA_WITH_HUMAN_SCORE_LABELS,
            )
            self.assertIn(
                "human_reusability",
                report["splits"]["development"],
            )
            self.assertNotIn("q-dev-1", stdout.getvalue())

    def test_unified_cli_runs_evaluator_with_human_score_sidecar(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset = copy.deepcopy(_dataset())
            dataset["records"] = [dataset["records"][0]]
            dataset_path = Path(temporary_directory) / "dataset.json"
            labels_path = Path(temporary_directory) / "human-scores.json"
            dataset_path.write_text(json.dumps(dataset), encoding="utf-8")
            labels_path.write_text(
                json.dumps(
                    _human_score_labels(
                        dataset,
                        ratings={"q-dev-1": {"a": 1, "b": 4}},
                    )
                ),
                encoding="utf-8",
            )

            captured = {}

            def run_and_capture(arguments, **kwargs):
                result = subprocess.run(
                    arguments,
                    **{
                        **kwargs,
                        "stdout": subprocess.PIPE,
                        "stderr": subprocess.PIPE,
                        "text": True,
                    },
                )
                captured["stdout"] = result.stdout
                captured["stderr"] = result.stderr
                return result

            answers = iter(
                (
                    os.fspath(dataset_path),
                    "1",
                    os.fspath(labels_path),
                    "",
                    "yes",
                )
            )
            output = StringIO()
            translator_cli.dispatch(
                "tm-decision-evaluate",
                process_runner=run_and_capture,
                input_fn=lambda _: next(answers),
                output=output,
            )

            report = json.loads(captured["stdout"])
            self.assertEqual(
                report["schema"],
                REPORT_SCHEMA_WITH_HUMAN_SCORE_LABELS,
            )
            self.assertEqual(report["evaluation_scope"], "development_only")
            self.assertEqual(
                report["splits"]["development"]["human_reusability"][
                    "candidate_label_count"
                ],
                2,
            )
            self.assertNotIn("q-dev-1", captured["stdout"])
            self.assertNotIn('"a"', captured["stdout"])
            self.assertEqual(captured["stderr"], "")
            self.assertIn(
                os.fspath(labels_path.resolve()),
                output.getvalue(),
            )

    def test_cli_prints_aggregate_report_and_rejects_invalid_input(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            dataset_path = Path(temporary_directory) / "dataset.json"
            dataset_path.write_text(
                json.dumps(_dataset()),
                encoding="utf-8",
            )
            stdout = StringIO()
            stderr = StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = main([os.fspath(dataset_path)])

            self.assertEqual(result, 0)
            self.assertEqual(stderr.getvalue(), "")
            report = json.loads(stdout.getvalue())
            self.assertEqual(report["schema"], REPORT_SCHEMA)
            self.assertEqual(report["evaluation_scope"], "development_only")
            self.assertEqual(set(report["splits"]), {"development"})
            self.assertNotIn("held_out", stdout.getvalue())
            self.assertNotIn("q-dev-1", stdout.getvalue())

            stdout = StringIO()
            stderr = StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = main(
                    [
                        os.fspath(dataset_path),
                        "--dev-policy",
                        "0.8:0.15",
                        "--dev-policy",
                        "0.95:0.15",
                    ]
                )

            self.assertEqual(result, 0)
            self.assertEqual(stderr.getvalue(), "")
            sweep = json.loads(stdout.getvalue())
            self.assertEqual(sweep["evaluation_scope"], "development_only")
            self.assertNotIn("held_out", sweep)

            stdout = StringIO()
            stderr = StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = main([os.fspath(dataset_path), "--split", "held_out"])

            self.assertEqual(result, 0)
            self.assertEqual(stderr.getvalue(), "")
            held_out_report = json.loads(stdout.getvalue())
            self.assertEqual(
                held_out_report["evaluation_scope"],
                "held_out_only",
            )
            self.assertEqual(set(held_out_report["splits"]), {"held_out"})
            self.assertNotIn("development", stdout.getvalue())

            stdout = StringIO()
            stderr = StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as error:
                    main(
                        [
                            os.fspath(dataset_path),
                            "--split",
                            "held_out",
                            "--dev-policy",
                            "0.8:0.15",
                        ]
                    )
            self.assertEqual(error.exception.code, 2)
            self.assertEqual(stdout.getvalue(), "")
            self.assertIn("--dev-policy", stderr.getvalue())

            invalid_dataset = copy.deepcopy(_dataset())
            invalid_dataset["records"][0]["translation"] = "content"
            dataset_path.write_text(
                json.dumps(invalid_dataset),
                encoding="utf-8",
            )
            stdout = StringIO()
            stderr = StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = main([os.fspath(dataset_path)])

            self.assertEqual(result, 2)
            self.assertEqual(stdout.getvalue(), "")
            self.assertNotIn("content", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
