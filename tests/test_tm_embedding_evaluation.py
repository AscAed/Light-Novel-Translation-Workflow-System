import contextlib
import io
import json
import math
import tempfile
import unittest
from pathlib import Path

from scripts.evaluate_tm_embeddings import main
from tm_embedding_evaluation import (
    evaluate_dataset,
    reject_duplicate_json_keys,
)
from tm_evaluation_statistics import QUERY_GROUP_SCHEMA


def _identity(model, dimensions=3):
    return {
        "schema_version": 1,
        "provider": "gemini",
        "protocol": "google-genai",
        "model": model,
        "task_type": "gemini-embedding-2-search-v1",
        "dimensions": dimensions,
    }


def _record(split, query_id, baseline_order, candidate_order, judgments):
    return {
        "split": split,
        "query_id": query_id,
        "candidate_ids": list(judgments),
        "baseline_order": baseline_order,
        "candidate_order": candidate_order,
        "judgments": judgments,
        "baseline_latency_ms": 10,
        "candidate_latency_ms": 15,
    }


def _dataset():
    return {
        "schema": "translatorai.tm-embedding-gold.v1",
        "experiment": {
            "dataset_id": "synthetic-embedding-gold",
            "baseline_index_id": "synthetic-baseline",
            "candidate_index_id": "synthetic-gemini-embedding-2",
            "baseline_embedding_identity": _identity("synthetic-embedding-v1"),
            "candidate_embedding_identity": _identity("gemini-embedding-2"),
        },
        "records": [
            _record(
                "development",
                "query-secret-dev-001",
                ["candidate-secret-a", "candidate-secret-b"],
                ["candidate-secret-b", "candidate-secret-a"],
                {
                    "candidate-secret-a": {
                        "relevant": True,
                        "translation_faithful": False,
                    },
                    "candidate-secret-b": {
                        "relevant": True,
                        "translation_faithful": True,
                    },
                },
            ),
            _record(
                "development",
                "query-secret-dev-002",
                ["candidate-secret-c"],
                [],
                {
                    "candidate-secret-c": {
                        "relevant": False,
                        "translation_faithful": True,
                    }
                },
            ),
            _record(
                "held_out",
                "query-secret-test-001",
                ["candidate-secret-d"],
                ["candidate-secret-d"],
                {
                    "candidate-secret-d": {
                        "relevant": True,
                        "translation_faithful": True,
                    }
                },
            ),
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
                    if record["query_id"] == "query-secret-dev-001"
                    else "chapter-dev-b"
                    if record["split"] == "development"
                    else "chapter-held-out"
                ),
            }
            for record in dataset["records"]
        ],
    }


class TranslationMemoryEmbeddingEvaluationTests(unittest.TestCase):
    def test_reports_quality_latency_and_harm_without_query_or_candidate_ids(self):
        report = evaluate_dataset(_dataset())
        development = report["splits"]["development"]

        self.assertEqual(development["query_count"], 2)
        self.assertEqual(
            development["rankings"]["usable"]["baseline"]["top1_accuracy"],
            0.0,
        )
        self.assertEqual(
            development["rankings"]["usable"]["candidate"]["top1_accuracy"],
            0.5,
        )
        self.assertEqual(development["usable_top1_accuracy_delta"], 0.5)
        self.assertEqual(
            development["top1_changes"],
            {
                "changed_count": 2,
                "beneficial_count": 1,
                "harmful_count": 0,
                "harmful_rate_of_changed": 0.0,
            },
        )
        self.assertEqual(
            development["query_latency_ms"],
            {
                "baseline_mean": 10.0,
                "baseline_p50": 10.0,
                "baseline_p95": 10.0,
                "baseline_observation_count": 2,
                "candidate_mean": 15.0,
                "candidate_p50": 15.0,
                "candidate_p95": 15.0,
                "candidate_observation_count": 2,
                "candidate_minus_baseline_mean_paired": 5.0,
                "candidate_minus_baseline_p50_paired": 5.0,
                "candidate_minus_baseline_p95_paired": 5.0,
                "paired_observation_count": 2,
            },
        )
        encoded_report = json.dumps(report)
        self.assertNotIn("query-secret", encoded_report)
        self.assertNotIn("candidate-secret", encoded_report)

    def test_optional_cluster_bootstrap_reports_quality_and_paired_latency(self):
        dataset = _dataset()
        report = evaluate_dataset(
            dataset,
            query_groups=_query_groups(dataset),
            bootstrap_resamples=500,
            bootstrap_seed=13,
        )
        development = report["splits"]["development"]["cluster_bootstrap"]

        self.assertEqual(report["schema"], "translatorai.tm-embedding-report.v3")
        self.assertEqual(
            development["metrics"]["usable_top1_accuracy_delta"]["estimate"],
            0.5,
        )
        self.assertEqual(
            development["metrics"][
                "candidate_minus_baseline_query_latency_ms"
            ]["ci_95_lower"],
            5.0,
        )
        self.assertEqual(
            development["metrics"][
                "candidate_minus_baseline_query_latency_ms"
            ]["ci_95_upper"],
            5.0,
        )
        encoded_report = json.dumps(report)
        self.assertNotIn("query-secret", encoded_report)
        self.assertNotIn("chapter-", encoded_report)
        self.assertNotIn("held_out", encoded_report)

    def test_cluster_bootstrap_rejects_incomplete_query_groups(self):
        dataset = _dataset()
        groups = _query_groups(dataset)
        groups["records"].pop()

        with self.assertRaisesRegex(ValueError, "cover every"):
            evaluate_dataset(dataset, query_groups=groups)

    def test_empty_retrieval_is_a_miss_and_identity_metadata_is_preserved(self):
        dataset = _dataset()
        report = evaluate_dataset(dataset)

        self.assertEqual(
            report["experiment"]["candidate_embedding_identity"],
            dataset["experiment"]["candidate_embedding_identity"],
        )
        self.assertEqual(
            report["splits"]["development"]["rankings"]["relevance"][
                "candidate"
            ]["hit_rate@8"],
            0.5,
        )

    def test_held_out_metrics_require_explicit_split_selection(self):
        dataset = _dataset()
        development_report = evaluate_dataset(dataset)
        held_out_report = evaluate_dataset(dataset, split="held_out")

        self.assertEqual(
            development_report["evaluation_scope"],
            "development_only",
        )
        self.assertEqual(
            set(development_report["splits"]),
            {"development"},
        )
        self.assertEqual(
            held_out_report["evaluation_scope"],
            "held_out_only",
        )
        self.assertEqual(set(held_out_report["splits"]), {"held_out"})

    def test_single_split_files_support_sequential_evaluation(self):
        for split in ("development", "held_out"):
            with self.subTest(split=split):
                dataset = _dataset()
                dataset["records"] = [
                    record
                    for record in dataset["records"]
                    if record["split"] == split
                ]
                report = evaluate_dataset(dataset, split=split)
                self.assertEqual(
                    report["evaluation_scope"],
                    f"{split}_only",
                )
                self.assertEqual(set(report["splits"]), {split})

        development_only = _dataset()
        development_only["records"] = [
            record
            for record in development_only["records"]
            if record["split"] == "development"
        ]
        with self.assertRaisesRegex(ValueError, "no held_out records"):
            evaluate_dataset(development_only, split="held_out")

    def test_accepts_endpoint_bound_openai_identity(self):
        dataset = _dataset()
        dataset["experiment"]["baseline_embedding_identity"] = {
            "schema_version": 2,
            "provider": "embed_primary",
            "protocol": "openai-compatible",
            "model": "synthetic-embedding-v1",
            "task_type": "default",
            "dimensions": 3,
            "endpoint_sha256": "a" * 64,
        }

        self.assertEqual(
            evaluate_dataset(dataset)["experiment"][
                "baseline_embedding_identity"
            ]["endpoint_sha256"],
            "a" * 64,
        )

    def test_large_finite_latency_samples_keep_report_json_finite(self):
        dataset = _dataset()
        for record in dataset["records"]:
            record["baseline_latency_ms"] = 1e308
            record["candidate_latency_ms"] = 1e308

        report = evaluate_dataset(dataset)
        baseline_mean = report["splits"]["development"]["query_latency_ms"][
            "baseline_mean"
        ]
        self.assertTrue(math.isfinite(baseline_mean))
        json.dumps(report, allow_nan=False)

    def test_latency_percentiles_report_tail_and_keep_empty_samples_null(self):
        dataset = _dataset()
        dataset["records"][0]["baseline_latency_ms"] = 1
        dataset["records"][1]["baseline_latency_ms"] = 101
        dataset["records"][0]["candidate_latency_ms"] = 5
        dataset["records"][1]["candidate_latency_ms"] = 205
        report = evaluate_dataset(dataset)
        latency = report["splits"]["development"]["query_latency_ms"]

        self.assertEqual(latency["baseline_p50"], 51)
        self.assertEqual(latency["baseline_p95"], 96)
        self.assertEqual(latency["candidate_p50"], 105)
        self.assertEqual(latency["candidate_p95"], 195)
        self.assertEqual(latency["candidate_minus_baseline_p50_paired"], 54)
        self.assertEqual(latency["candidate_minus_baseline_p95_paired"], 99)

        dataset["records"][0]["baseline_latency_ms"] = None
        dataset["records"][1]["baseline_latency_ms"] = None
        empty = evaluate_dataset(dataset)["splits"]["development"]["query_latency_ms"]
        self.assertIsNone(empty["baseline_p50"])
        self.assertIsNone(empty["baseline_p95"])

    def test_rejects_duplicate_or_unknown_ranked_ids(self):
        cases = []
        duplicate = _dataset()
        duplicate["records"][0]["candidate_order"] = [
            "candidate-secret-b",
            "candidate-secret-b",
        ]
        cases.append(duplicate)
        unknown = _dataset()
        unknown["records"][0]["candidate_order"] = ["outside-candidate-set"]
        cases.append(unknown)

        for dataset in cases:
            with self.subTest(order=dataset["records"][0]["candidate_order"]):
                with self.assertRaisesRegex(ValueError, "candidate_ids"):
                    evaluate_dataset(dataset)

    def test_rejects_text_fields_bad_identities_and_missing_split(self):
        cases = []
        with_text = _dataset()
        with_text["records"][0]["query_text"] = "source text"
        cases.append((with_text, "invalid fields"))
        bad_identity = _dataset()
        bad_identity["experiment"]["candidate_embedding_identity"][
            "endpoint_sha256"
        ] = "not-a-digest"
        cases.append((bad_identity, "schema version"))
        for dataset, message in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    evaluate_dataset(dataset)

    def test_rejects_invalid_labels_duplicate_queries_and_latency(self):
        cases = []
        non_boolean = _dataset()
        non_boolean["records"][0]["judgments"]["candidate-secret-a"][
            "relevant"
        ] = 1
        cases.append((non_boolean, "boolean labels"))
        duplicate_query = _dataset()
        duplicate_query["records"][1]["query_id"] = "query-secret-dev-001"
        cases.append((duplicate_query, "repeats a query_id"))
        bad_latency = _dataset()
        bad_latency["records"][0]["candidate_latency_ms"] = float("inf")
        cases.append((bad_latency, "finite non-negative"))

        for dataset, message in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    evaluate_dataset(dataset)

    def test_rejects_duplicate_json_keys(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON field"):
            json.loads(
                '{"schema":"one","schema":"two"}',
                object_pairs_hook=reject_duplicate_json_keys,
            )

    def test_cli_emits_aggregate_report_and_sanitizes_invalid_input(self):
        dataset = _dataset()
        with tempfile.TemporaryDirectory() as temporary:
            dataset_path = Path(temporary) / "evaluation.json"
            dataset_path.write_text(
                json.dumps(dataset),
                encoding="utf-8",
            )
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main([str(dataset_path)]), 0)
            self.assertIn('"schema": "translatorai.tm-embedding-report.v2"', output.getvalue())
            self.assertIn('"evaluation_scope": "development_only"', output.getvalue())
            self.assertNotIn("query-secret", output.getvalue())
            self.assertNotIn("candidate-secret", output.getvalue())

            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(
                    main([str(dataset_path), "--split", "held_out"]),
                    0,
                )
            self.assertIn('"evaluation_scope": "held_out_only"', output.getvalue())
            self.assertNotIn("development", output.getvalue())

    def test_cli_loads_content_free_query_group_sidecar(self):
        dataset = _dataset()
        with tempfile.TemporaryDirectory() as temporary:
            dataset_path = Path(temporary) / "evaluation.json"
            groups_path = Path(temporary) / "query-groups.json"
            dataset_path.write_text(json.dumps(dataset), encoding="utf-8")
            groups_path.write_text(
                json.dumps(_query_groups(dataset)),
                encoding="utf-8",
            )
            output = io.StringIO()
            error = io.StringIO()
            with (
                contextlib.redirect_stdout(output),
                contextlib.redirect_stderr(error),
            ):
                result = main(
                    [
                        str(dataset_path),
                        "--query-groups",
                        str(groups_path),
                        "--bootstrap-resamples",
                        "100",
                        "--bootstrap-seed",
                        "17",
                    ]
                )

            self.assertEqual(result, 0)
            self.assertEqual(error.getvalue(), "")
            self.assertIn(
                '"schema": "translatorai.tm-embedding-report.v3"',
                output.getvalue(),
            )
            self.assertNotIn("query-secret", output.getvalue())
            self.assertNotIn("chapter-", output.getvalue())

            dataset_path.write_text(
                '{"schema":"invalid","schema":"duplicate"}',
                encoding="utf-8",
            )
            output = io.StringIO()
            errors = io.StringIO()
            with (
                contextlib.redirect_stdout(output),
                contextlib.redirect_stderr(errors),
            ):
                self.assertEqual(main([str(dataset_path)]), 2)
            self.assertEqual(output.getvalue(), "")
            self.assertIn("ValueError", errors.getvalue())
            self.assertNotIn("duplicate", errors.getvalue())
