"""Shared offline statistics for translation-memory evaluations."""

import math
import random
import re


QUERY_GROUP_SCHEMA = "translatorai.tm-evaluation-query-groups.v1"
CLUSTER_BOOTSTRAP_SCHEMA = "translatorai.tm-cluster-bootstrap.v1"
DEFAULT_BOOTSTRAP_RESAMPLES = 2000
DEFAULT_BOOTSTRAP_SEED = 0
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_SPLITS = {"development", "held_out"}
_MIN_BOOTSTRAP_RESAMPLES = 100
_MAX_BOOTSTRAP_RESAMPLES = 20000
_MAX_GROUPS = 10000
_MAX_BOOTSTRAP_GROUP_DRAWS = 20000000


def validate_query_groups(payload, *, dataset_id, dataset_records):
    """Validate a complete, content-free query-to-chapter mapping."""
    _require_fields(payload, {"schema", "experiment", "records"}, "query groups")
    if payload["schema"] != QUERY_GROUP_SCHEMA:
        raise ValueError("Query-group schema is unsupported.")
    experiment = payload["experiment"]
    _require_fields(
        experiment,
        {"dataset_id", "grouping_policy_id"},
        "query-group experiment",
    )
    if experiment["dataset_id"] != dataset_id:
        raise ValueError("Query groups belong to a different dataset.")
    _identifier(experiment["grouping_policy_id"], "grouping_policy_id")

    expected_splits = {
        record["query_id"]: record["split"] for record in dataset_records
    }
    if not isinstance(payload["records"], list):
        raise ValueError("Query-group records must be a list.")

    query_to_group = {}
    group_to_split = {}
    for index, record in enumerate(payload["records"], start=1):
        label = f"query-group record {index}"
        _require_fields(record, {"split", "query_id", "group_id"}, label)
        split = record["split"]
        if not isinstance(split, str) or split not in _SPLITS:
            raise ValueError(f"{label} has an unsupported split.")
        query_id = _identifier(record["query_id"], f"{label} query_id")
        group_id = _identifier(record["group_id"], f"{label} group_id")
        if query_id in query_to_group:
            raise ValueError("Query groups repeat a query_id.")
        if query_id not in expected_splits:
            raise ValueError("Query groups contain an unknown query_id.")
        if expected_splits[query_id] != split:
            raise ValueError("Query-group split does not match the dataset.")
        previous_split = group_to_split.setdefault(group_id, split)
        if previous_split != split:
            raise ValueError(
                "A query group cannot cross development and held_out splits."
            )
        query_to_group[query_id] = group_id

    if set(query_to_group) != set(expected_splits):
        raise ValueError("Query groups must cover every dataset query exactly once.")
    return query_to_group


def query_weighted_cluster_bootstrap(
    query_to_group,
    metric_values,
    *,
    resamples=DEFAULT_BOOTSTRAP_RESAMPLES,
    seed=DEFAULT_BOOTSTRAP_SEED,
):
    """Estimate query-weighted means and percentile CIs by resampling groups."""
    if (
        isinstance(resamples, bool)
        or not isinstance(resamples, int)
        or not _MIN_BOOTSTRAP_RESAMPLES <= resamples <= _MAX_BOOTSTRAP_RESAMPLES
    ):
        raise ValueError(
            f"Bootstrap resamples must be {_MIN_BOOTSTRAP_RESAMPLES} to "
            f"{_MAX_BOOTSTRAP_RESAMPLES}."
        )
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("Bootstrap seed must be a non-negative integer.")
    if not isinstance(query_to_group, dict) or not query_to_group:
        raise ValueError("Query-group mapping must not be empty.")
    if not isinstance(metric_values, dict) or not metric_values:
        raise ValueError("Bootstrap metrics must not be empty.")

    for query_id, group_id in query_to_group.items():
        _identifier(query_id, "query_id")
        _identifier(group_id, "group_id")

    normalized_metrics = {}
    for metric_name, values in metric_values.items():
        _identifier(metric_name, "metric name")
        if not isinstance(values, dict):
            raise ValueError(f"Metric {metric_name} values must be a mapping.")
        unknown_queries = set(values) - set(query_to_group)
        if unknown_queries:
            raise ValueError(f"Metric {metric_name} contains an unknown query.")
        normalized = {}
        for query_id, value in values.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"Metric {metric_name} values must be finite numbers.")
            try:
                numeric = float(value)
            except (OverflowError, ValueError) as exc:
                raise ValueError(
                    f"Metric {metric_name} values must be finite numbers."
                ) from exc
            if not math.isfinite(numeric):
                raise ValueError(
                    f"Metric {metric_name} values must be finite numbers."
                )
            normalized[query_id] = numeric
        normalized_metrics[metric_name] = normalized

    estimated_group_draws = sum(
        len({query_to_group[query_id] for query_id in values}) * resamples
        for values in normalized_metrics.values()
        if len({query_to_group[query_id] for query_id in values}) > 1
    )
    if estimated_group_draws > _MAX_BOOTSTRAP_GROUP_DRAWS:
        raise ValueError(
            "Bootstrap request exceeds the 20000000 metric-group draw limit."
        )

    rng = random.Random(seed)
    all_group_ids = sorted(set(query_to_group.values()))
    if len(all_group_ids) > _MAX_GROUPS:
        raise ValueError(f"Bootstrap supports at most {_MAX_GROUPS} groups.")
    metric_results = {}
    for metric_name, values in normalized_metrics.items():
        grouped_values = {}
        for query_id, value in values.items():
            group_id = query_to_group[query_id]
            grouped_values.setdefault(group_id, []).append(value)
        groups = {
            group_id: (
                math.fsum(value / len(group_values) for value in group_values),
                len(group_values),
            )
            for group_id, group_values in grouped_values.items()
        }
        active_groups = sorted(groups)
        query_count = len(values)
        point_estimate = (
            math.fsum(value / query_count for value in values.values())
            if query_count
            else None
        )

        if not query_count:
            metric_results[metric_name] = {
                "estimate": None,
                "query_count": 0,
                "group_count": 0,
                "interval_status": "no_observations",
                "ci_95_lower": None,
                "ci_95_upper": None,
            }
            continue
        if len(active_groups) < 2:
            metric_results[metric_name] = {
                "estimate": _round_or_none(point_estimate),
                "query_count": query_count,
                "group_count": len(active_groups),
                "interval_status": "insufficient_groups",
                "ci_95_lower": None,
                "ci_95_upper": None,
            }
            continue

        samples = []
        for _ in range(resamples):
            sampled_groups = rng.choices(active_groups, k=len(active_groups))
            count = sum(groups[group_id][1] for group_id in sampled_groups)
            samples.append(
                math.fsum(
                    groups[group_id][0] * (groups[group_id][1] / count)
                    for group_id in sampled_groups
                )
            )
        samples.sort()
        metric_results[metric_name] = {
            "estimate": _round_or_none(point_estimate),
            "query_count": query_count,
            "group_count": len(active_groups),
            "interval_status": "estimated",
            "ci_95_lower": _round_or_none(_percentile(samples, 0.025)),
            "ci_95_upper": _round_or_none(_percentile(samples, 0.975)),
        }

    return {
        "schema": CLUSTER_BOOTSTRAP_SCHEMA,
        "method": "query_weighted_cluster_percentile",
        "confidence_level": 0.95,
        "resamples": resamples,
        "seed": seed,
        "warnings": (
            ["fewer_than_20_groups"]
            if any(
                0 < result["group_count"] < 20
                for result in metric_results.values()
            )
            else []
        ),
        "metrics": metric_results,
    }


def _percentile(ordered_values, fraction):
    position = (len(ordered_values) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered_values) - 1)
    weight = position - lower
    return (
        ordered_values[lower] * (1 - weight)
        + ordered_values[upper] * weight
    )


def _round_or_none(value):
    return None if value is None else round(value, 6)


def _identifier(value, label):
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise ValueError(f"{label} must be a short opaque identifier.")
    return value


def _require_fields(value, expected, label):
    if not isinstance(value, dict) or set(value) != expected:
        raise ValueError(f"{label} has invalid fields.")
