import unittest

from tm_evaluation_statistics import (
    CLUSTER_BOOTSTRAP_SCHEMA,
    QUERY_GROUP_SCHEMA,
    query_weighted_cluster_bootstrap,
    validate_query_groups,
)


def _groups():
    return {
        "schema": QUERY_GROUP_SCHEMA,
        "experiment": {
            "dataset_id": "synthetic-dataset",
            "grouping_policy_id": "chapter-v1",
        },
        "records": [
            {
                "split": "development",
                "query_id": "q1",
                "group_id": "chapter-a",
            },
            {
                "split": "development",
                "query_id": "q2",
                "group_id": "chapter-a",
            },
            {
                "split": "development",
                "query_id": "q3",
                "group_id": "chapter-b",
            },
            {
                "split": "held_out",
                "query_id": "q4",
                "group_id": "chapter-c",
            },
        ],
    }


def _dataset_records():
    return [
        {"split": "development", "query_id": "q1"},
        {"split": "development", "query_id": "q2"},
        {"split": "development", "query_id": "q3"},
        {"split": "held_out", "query_id": "q4"},
    ]


class TranslationMemoryEvaluationStatisticsTests(unittest.TestCase):
    def test_validates_complete_content_free_groups_without_split_leakage(self):
        query_to_group = validate_query_groups(
            _groups(),
            dataset_id="synthetic-dataset",
            dataset_records=_dataset_records(),
        )

        self.assertEqual(query_to_group["q1"], query_to_group["q2"])
        self.assertNotEqual(query_to_group["q1"], query_to_group["q4"])

    def test_rejects_incomplete_unknown_duplicate_and_cross_split_groups(self):
        payload = _groups()
        payload["records"] = payload["records"][:-1]
        with self.assertRaisesRegex(ValueError, "cover every"):
            validate_query_groups(
                payload,
                dataset_id="synthetic-dataset",
                dataset_records=_dataset_records(),
            )

        payload = _groups()
        payload["records"][0]["query_id"] = "unknown"
        with self.assertRaisesRegex(ValueError, "unknown query"):
            validate_query_groups(
                payload,
                dataset_id="synthetic-dataset",
                dataset_records=_dataset_records(),
            )

        payload = _groups()
        payload["records"][1]["group_id"] = payload["records"][3]["group_id"]
        with self.assertRaisesRegex(ValueError, "cannot cross"):
            validate_query_groups(
                payload,
                dataset_id="synthetic-dataset",
                dataset_records=_dataset_records(),
            )

    def test_bootstrap_is_repeatable_and_reports_only_aggregate_values(self):
        query_to_group = {
            "q1": "chapter-a",
            "q2": "chapter-a",
            "q3": "chapter-b",
        }
        metrics = {
            "paired_quality_delta": {"q1": 1, "q2": 1, "q3": 0},
            "paired_latency_delta_ms": {"q1": 5, "q2": 5, "q3": 5},
        }
        report = query_weighted_cluster_bootstrap(
            query_to_group,
            metrics,
            resamples=500,
            seed=19,
        )

        self.assertEqual(report["schema"], CLUSTER_BOOTSTRAP_SCHEMA)
        self.assertEqual(report["resamples"], 500)
        self.assertEqual(
            report["method"],
            "query_weighted_cluster_percentile",
        )
        self.assertEqual(report["metrics"]["paired_quality_delta"]["estimate"], 0.666667)
        self.assertEqual(
            report["metrics"]["paired_latency_delta_ms"]["ci_95_lower"],
            5.0,
        )
        self.assertEqual(
            report["metrics"]["paired_latency_delta_ms"]["ci_95_upper"],
            5.0,
        )
        self.assertEqual(
            report,
            query_weighted_cluster_bootstrap(
                query_to_group,
                metrics,
                resamples=500,
                seed=19,
            ),
        )
        self.assertNotIn("q1", str(report))
        self.assertNotIn("chapter-a", str(report))
        self.assertIn("fewer_than_20_groups", report["warnings"])

    def test_reports_insufficient_groups_and_empty_metric_without_interval(self):
        report = query_weighted_cluster_bootstrap(
            {"q1": "only-chapter"},
            {"quality_delta": {"q1": 0}, "latency_delta_ms": {}},
        )

        self.assertEqual(
            report["metrics"]["quality_delta"]["interval_status"],
            "insufficient_groups",
        )
        self.assertIsNone(report["metrics"]["quality_delta"]["ci_95_lower"])
        self.assertEqual(
            report["metrics"]["latency_delta_ms"]["interval_status"],
            "no_observations",
        )
        self.assertIn("fewer_than_20_groups", report["warnings"])

    def test_rejects_invalid_resample_limits_seeds_and_non_finite_values(self):
        with self.assertRaisesRegex(ValueError, "100 to 20000"):
            query_weighted_cluster_bootstrap(
                {"q1": "a", "q2": "b"},
                {"delta": {"q1": 0, "q2": 1}},
                resamples=99,
            )
        with self.assertRaisesRegex(ValueError, "seed"):
            query_weighted_cluster_bootstrap(
                {"q1": "a", "q2": "b"},
                {"delta": {"q1": 0, "q2": 1}},
                seed=-1,
            )
        with self.assertRaisesRegex(ValueError, "finite numbers"):
            query_weighted_cluster_bootstrap(
                {"q1": "a", "q2": "b"},
                {"delta": {"q1": float("nan"), "q2": 1}},
            )

    def test_rejects_bootstrap_requests_over_the_computation_limit(self):
        groups = {
            f"q{index}": f"g{index}"
            for index in range(1, 502)
        }
        metric_values = {
            "quality_delta": {query_id: 0.0 for query_id in groups},
            "latency_delta_ms": {query_id: 0.0 for query_id in groups},
        }

        with self.assertRaisesRegex(ValueError, "20000000 metric-group draw limit"):
            query_weighted_cluster_bootstrap(
                groups,
                metric_values,
                resamples=20000,
            )


if __name__ == "__main__":
    unittest.main()
