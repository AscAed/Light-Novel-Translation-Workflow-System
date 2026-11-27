"""Offline metrics for comparing reviewed translation-memory embedding indexes."""

import math
import re

from tm_evaluation_statistics import (
    DEFAULT_BOOTSTRAP_RESAMPLES,
    DEFAULT_BOOTSTRAP_SEED,
    query_weighted_cluster_bootstrap,
    validate_query_groups,
)


DATASET_SCHEMA = "translatorai.tm-embedding-gold.v1"
REPORT_SCHEMA = "translatorai.tm-embedding-report.v2"
REPORT_SCHEMA_WITH_QUERY_GROUPS = "translatorai.tm-embedding-report.v3"
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_ENDPOINT_DIGEST = re.compile(r"[a-f0-9]{64}\Z")
_SPLITS = {"development", "held_out"}
_RANK_CUTOFFS = (1, 3, 5, 8)
_MAX_CANDIDATES = 128
_MAX_RANKED_RESULTS = 8
_IDENTITY_V1_FIELDS = {
    "schema_version",
    "provider",
    "protocol",
    "model",
    "task_type",
    "dimensions",
}
_IDENTITY_V2_FIELDS = _IDENTITY_V1_FIELDS | {"endpoint_sha256"}


def reject_duplicate_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Evaluation data contains a duplicate JSON field.")
        result[key] = value
    return result


def validate_dataset(dataset):
    _require_fields(dataset, {"schema", "experiment", "records"}, "dataset")
    if dataset["schema"] != DATASET_SCHEMA:
        raise ValueError("Evaluation dataset schema is unsupported.")

    experiment = dataset["experiment"]
    _require_fields(
        experiment,
        {
            "dataset_id",
            "baseline_index_id",
            "candidate_index_id",
            "baseline_embedding_identity",
            "candidate_embedding_identity",
        },
        "experiment",
    )
    for field in ("dataset_id", "baseline_index_id", "candidate_index_id"):
        _identifier(experiment[field], f"experiment {field}")
    if experiment["baseline_index_id"] == experiment["candidate_index_id"]:
        raise ValueError("Baseline and candidate index IDs must differ.")
    _validate_identity(
        experiment["baseline_embedding_identity"],
        "experiment baseline_embedding_identity",
    )
    _validate_identity(
        experiment["candidate_embedding_identity"],
        "experiment candidate_embedding_identity",
    )

    if not isinstance(dataset["records"], list) or not dataset["records"]:
        raise ValueError("Evaluation dataset must contain records.")

    validated = []
    seen_queries = set()
    for index, record in enumerate(dataset["records"], start=1):
        label = f"record {index}"
        _require_fields(
            record,
            {
                "split",
                "query_id",
                "candidate_ids",
                "baseline_order",
                "candidate_order",
                "judgments",
                "baseline_latency_ms",
                "candidate_latency_ms",
            },
            label,
        )

        split = record["split"]
        if not isinstance(split, str) or split not in _SPLITS:
            raise ValueError(f"{label} has an unsupported split.")
        query_id = _identifier(record["query_id"], f"{label} query_id")
        if query_id in seen_queries:
            raise ValueError("Evaluation data repeats a query_id across splits.")
        seen_queries.add(query_id)

        candidate_ids = record["candidate_ids"]
        if (
            not isinstance(candidate_ids, list)
            or not 1 <= len(candidate_ids) <= _MAX_CANDIDATES
        ):
            raise ValueError(
                f"{label} must contain 1 to {_MAX_CANDIDATES} candidate IDs."
            )
        candidate_ids = [
            _identifier(value, f"{label} candidate ID")
            for value in candidate_ids
        ]
        if len(set(candidate_ids)) != len(candidate_ids):
            raise ValueError(f"{label} repeats a candidate ID.")
        candidate_id_set = set(candidate_ids)

        baseline_order = _ranking_subset(
            record["baseline_order"],
            candidate_id_set,
            f"{label} baseline_order",
        )
        candidate_order = _ranking_subset(
            record["candidate_order"],
            candidate_id_set,
            f"{label} candidate_order",
        )

        judgments = record["judgments"]
        if not isinstance(judgments, dict) or set(judgments) != candidate_id_set:
            raise ValueError(
                f"{label} judgments must match its candidate IDs exactly."
            )
        normalized_judgments = {}
        for candidate_id, judgment in judgments.items():
            _require_fields(
                judgment,
                {"relevant", "translation_faithful"},
                f"{label} judgment",
            )
            relevant = judgment["relevant"]
            faithful = judgment["translation_faithful"]
            if type(relevant) is not bool or type(faithful) is not bool:
                raise ValueError(
                    f"{label} judgments must use boolean labels."
                )
            normalized_judgments[candidate_id] = {
                "relevant": relevant,
                "translation_faithful": faithful,
            }

        validated.append(
            {
                "split": split,
                "query_id": query_id,
                "candidate_ids": candidate_ids,
                "baseline_order": baseline_order,
                "candidate_order": candidate_order,
                "judgments": normalized_judgments,
                "baseline_latency_ms": _optional_latency(
                    record["baseline_latency_ms"],
                    f"{label} baseline_latency_ms",
                ),
                "candidate_latency_ms": _optional_latency(
                    record["candidate_latency_ms"],
                    f"{label} candidate_latency_ms",
                ),
            }
        )

    return validated


def evaluate_dataset(
    dataset,
    *,
    split="development",
    query_groups=None,
    bootstrap_resamples=DEFAULT_BOOTSTRAP_RESAMPLES,
    bootstrap_seed=DEFAULT_BOOTSTRAP_SEED,
):
    """Return aggregate metrics for one explicitly selected split."""
    if not isinstance(split, str) or split not in _SPLITS:
        raise ValueError("Evaluation split must be development or held_out.")
    records = validate_dataset(dataset)
    query_to_group = None
    if query_groups is not None:
        query_to_group = validate_query_groups(
            query_groups,
            dataset_id=dataset["experiment"]["dataset_id"],
            dataset_records=records,
        )
    selected_records = [
        record for record in records if record["split"] == split
    ]
    if not selected_records:
        raise ValueError(f"Evaluation dataset has no {split} records.")
    summary = _summarize_split(selected_records)
    if query_to_group is not None:
        summary["cluster_bootstrap"] = _embedding_cluster_bootstrap(
            selected_records,
            query_to_group,
            resamples=bootstrap_resamples,
            seed=bootstrap_seed,
        )
    return {
        "schema": (
            REPORT_SCHEMA_WITH_QUERY_GROUPS
            if query_to_group is not None
            else REPORT_SCHEMA
        ),
        "experiment": dict(dataset["experiment"]),
        "evaluation_scope": f"{split}_only",
        "splits": {split: summary},
    }


def _embedding_cluster_bootstrap(records, query_to_group, *, resamples, seed):
    delta_values = {}
    latency_delta_values = {}
    for record in records:
        query_id = record["query_id"]
        baseline_top = _top1(record["baseline_order"])
        candidate_top = _top1(record["candidate_order"])
        judgments = record["judgments"]

        def is_usable(candidate_id):
            return candidate_id is not None and (
                judgments[candidate_id]["relevant"]
                and judgments[candidate_id]["translation_faithful"]
            )

        delta_values[query_id] = float(is_usable(candidate_top)) - float(
            is_usable(baseline_top)
        )
        if (
            record["baseline_latency_ms"] is not None
            and record["candidate_latency_ms"] is not None
        ):
            latency_delta_values[query_id] = (
                record["candidate_latency_ms"] - record["baseline_latency_ms"]
            )
    return query_weighted_cluster_bootstrap(
        query_to_group,
        {
            "usable_top1_accuracy_delta": delta_values,
            "candidate_minus_baseline_query_latency_ms": latency_delta_values,
        },
        resamples=resamples,
        seed=seed,
    )


def _summarize_split(records):
    dimensions = {
        "relevance": lambda judgment: judgment["relevant"],
        "translation_faithful": lambda judgment: judgment["translation_faithful"],
        "usable": lambda judgment: (
            judgment["relevant"] and judgment["translation_faithful"]
        ),
    }
    rankings = {}
    for name, accepts in dimensions.items():
        baseline_hits = [
            _ranking_hits(record, "baseline_order", accepts)
            for record in records
        ]
        candidate_hits = [
            _ranking_hits(record, "candidate_order", accepts)
            for record in records
        ]
        rankings[name] = {
            "baseline": _ranking_metrics(baseline_hits, len(records)),
            "candidate": _ranking_metrics(candidate_hits, len(records)),
        }

    changed_top1 = 0
    beneficial = 0
    harmful = 0
    usable = dimensions["usable"]
    for record in records:
        baseline_top1 = _top1(record["baseline_order"])
        candidate_top1 = _top1(record["candidate_order"])
        if baseline_top1 == candidate_top1:
            continue
        changed_top1 += 1
        judgments = record["judgments"]
        baseline_usable = (
            baseline_top1 is not None and usable(judgments[baseline_top1])
        )
        candidate_usable = (
            candidate_top1 is not None and usable(judgments[candidate_top1])
        )
        if candidate_usable and not baseline_usable:
            beneficial += 1
        elif baseline_usable and not candidate_usable:
            harmful += 1

    baseline_latency = [
        record["baseline_latency_ms"]
        for record in records
        if record["baseline_latency_ms"] is not None
    ]
    candidate_latency = [
        record["candidate_latency_ms"]
        for record in records
        if record["candidate_latency_ms"] is not None
    ]
    paired_latencies = [
        record["candidate_latency_ms"] - record["baseline_latency_ms"]
        for record in records
        if (
            record["baseline_latency_ms"] is not None
            and record["candidate_latency_ms"] is not None
        )
    ]
    return {
        "query_count": len(records),
        "rankings": rankings,
        "usable_top1_accuracy_delta": round(
            rankings["usable"]["candidate"]["top1_accuracy"]
            - rankings["usable"]["baseline"]["top1_accuracy"],
            6,
        ),
        "top1_changes": {
            "changed_count": changed_top1,
            "beneficial_count": beneficial,
            "harmful_count": harmful,
            "harmful_rate_of_changed": _ratio(harmful, changed_top1),
        },
        "query_latency_ms": {
            "baseline_mean": _mean(baseline_latency),
            "baseline_p50": _percentile(baseline_latency, 0.5),
            "baseline_p95": _percentile(baseline_latency, 0.95),
            "baseline_observation_count": len(baseline_latency),
            "candidate_mean": _mean(candidate_latency),
            "candidate_p50": _percentile(candidate_latency, 0.5),
            "candidate_p95": _percentile(candidate_latency, 0.95),
            "candidate_observation_count": len(candidate_latency),
            "candidate_minus_baseline_mean_paired": _mean(paired_latencies),
            "candidate_minus_baseline_p50_paired": _percentile(
                paired_latencies,
                0.5,
            ),
            "candidate_minus_baseline_p95_paired": _percentile(
                paired_latencies,
                0.95,
            ),
            "paired_observation_count": len(paired_latencies),
        },
    }


def _ranking_hits(record, order_field, accepts):
    order = record[order_field]
    judgments = record["judgments"]
    first_relevant_rank = next(
        (
            rank
            for rank, candidate_id in enumerate(order, start=1)
            if accepts(judgments[candidate_id])
        ),
        None,
    )
    return {
        "top1": bool(order and accepts(judgments[order[0]])),
        "cutoffs": {
            cutoff: {
                "hit": (
                    first_relevant_rank is not None
                    and first_relevant_rank <= cutoff
                ),
                "reciprocal_rank": (
                    1 / first_relevant_rank
                    if first_relevant_rank is not None
                    and first_relevant_rank <= cutoff
                    else 0.0
                ),
            }
            for cutoff in _RANK_CUTOFFS
        },
    }


def _ranking_metrics(query_hits, query_count):
    result = {
        "top1_accuracy": _ratio(
            sum(hit["top1"] for hit in query_hits),
            query_count,
        )
    }
    for cutoff in _RANK_CUTOFFS:
        suffix = f"@{cutoff}"
        result[f"hit_rate{suffix}"] = _ratio(
            sum(hit["cutoffs"][cutoff]["hit"] for hit in query_hits),
            query_count,
        )
        result[f"mrr{suffix}"] = _ratio(
            sum(
                hit["cutoffs"][cutoff]["reciprocal_rank"]
                for hit in query_hits
            ),
            query_count,
        )
    return result


def _top1(order):
    return order[0] if order else None


def _validate_identity(value, label):
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an embedding identity object.")
    fields = frozenset(value)
    if fields not in {
        frozenset(_IDENTITY_V1_FIELDS),
        frozenset(_IDENTITY_V2_FIELDS),
    }:
        raise ValueError(f"{label} has invalid fields.")
    version = value["schema_version"]
    dimensions = value["dimensions"]
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version not in (1, 2)
        or isinstance(dimensions, bool)
        or not isinstance(dimensions, int)
        or not 1 <= dimensions <= 65536
    ):
        raise ValueError(f"{label} has invalid schema or dimensions.")
    if (version == 1) != (fields == frozenset(_IDENTITY_V1_FIELDS)):
        raise ValueError(f"{label} fields do not match its schema version.")
    for field in ("provider", "protocol", "model", "task_type"):
        _identifier(value[field], f"{label} {field}")
    expected_version = {
        "google-genai": 1,
        "openai-compatible": 2,
    }.get(value["protocol"])
    if expected_version is None or version != expected_version:
        raise ValueError(f"{label} protocol does not match its schema version.")
    if version == 2 and (
        not isinstance(value["endpoint_sha256"], str)
        or not _ENDPOINT_DIGEST.fullmatch(value["endpoint_sha256"])
    ):
        raise ValueError(f"{label} endpoint_sha256 is invalid.")


def _ranking_subset(value, candidate_ids, label):
    if (
        not isinstance(value, list)
        or len(value) > _MAX_RANKED_RESULTS
    ):
        raise ValueError(
            f"{label} must contain at most {_MAX_RANKED_RESULTS} ranked IDs."
        )
    ranking = [_identifier(item, f"{label} candidate ID") for item in value]
    if len(set(ranking)) != len(ranking) or not set(ranking) <= candidate_ids:
        raise ValueError(
            f"{label} must contain unique IDs from candidate_ids."
        )
    return ranking


def _identifier(value, label):
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise ValueError(f"{label} must be a short non-text identifier.")
    return value


def _optional_latency(value, label):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite non-negative number.")
    try:
        normalized = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(
            f"{label} must be a finite non-negative number."
        ) from exc
    if not math.isfinite(normalized) or normalized < 0:
        raise ValueError(f"{label} must be a finite non-negative number.")
    return normalized


def _mean(values):
    if not values:
        return None
    count = len(values)
    return round(math.fsum(value / count for value in values), 6)


def _percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    value = ordered[lower] * (1 - weight) + ordered[upper] * weight
    return round(value, 6)


def _ratio(numerator, denominator):
    if denominator == 0:
        return None
    return round(numerator / denominator, 6)


def _require_fields(value, expected, label):
    if not isinstance(value, dict) or set(value) != expected:
        raise ValueError(f"{label} has invalid fields.")
