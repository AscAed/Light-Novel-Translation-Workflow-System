"""Offline paired evaluation for Embedding and Gemini Decision combinations."""

from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path

from tm_decision_evaluation import validate_dataset as validate_decision_dataset
from tm_embedding_evaluation import validate_dataset as validate_embedding_dataset
from tm_evaluation_statistics import (
    DEFAULT_BOOTSTRAP_RESAMPLES,
    DEFAULT_BOOTSTRAP_SEED,
    query_weighted_cluster_bootstrap,
    validate_query_groups,
)
from utils import open_regular_file, resolve_child_path, write_new_child_bytes_atomically


REPORT_SCHEMA = "translatorai.tm-model-ablation-report.v1"
DEVELOPMENT_FREEZE_SCHEMA = "translatorai.tm-model-ablation-development-freeze.v1"
HELD_OUT_RESULT_SCHEMA = "translatorai.tm-model-ablation-held-out-result.v1"
_METHODS = ("cosine", "noul", "choice", "score")
_DIMENSIONS = {
    "relevance": lambda judgment: judgment["relevant"],
    "translation_faithful": lambda judgment: judgment["translation_faithful"],
    "usable": lambda judgment: (
        judgment["relevant"] and judgment["translation_faithful"]
    ),
}
_DECISION_STATUSES = (
    "not_requested",
    "promoted",
    "unchanged",
    "uncertain",
    "prompt_blocked",
    "invalid_response",
    "request_error",
)
_CHOICE_STATUSES = (
    "not_requested",
    "promoted",
    "unchanged",
    "uncertain",
    "no_usable_candidate",
    "prompt_blocked",
    "invalid_response",
    "request_error",
)
_SCORE_STATUSES = (
    "not_requested",
    "valid",
    "prompt_blocked",
    "invalid_response",
    "request_error",
)
_RANK_CUTOFFS = (1, 3, 5, 8)


def evaluate_model_ablation(
    embedding_dataset,
    baseline_decision_dataset,
    candidate_decision_dataset,
    *,
    split="development",
    query_groups=None,
    bootstrap_resamples=DEFAULT_BOOTSTRAP_RESAMPLES,
    bootstrap_seed=DEFAULT_BOOTSTRAP_SEED,
):
    """Evaluate the 2x2 Embedding x Decision ranking experiment."""
    if split not in {"development", "held_out"}:
        raise ValueError("Evaluation split must be development or held_out.")

    embedding_records = validate_embedding_dataset(embedding_dataset)
    baseline_decision_records = validate_decision_dataset(
        baseline_decision_dataset
    )
    candidate_decision_records = validate_decision_dataset(
        candidate_decision_dataset
    )
    experiment = _validate_experiments(
        embedding_dataset["experiment"],
        baseline_decision_dataset["experiment"],
        candidate_decision_dataset["experiment"],
    )

    records_by_query = {record["query_id"]: record for record in embedding_records}
    baseline_decisions = _validate_arm_records(
        baseline_decision_records,
        records_by_query,
        index_order_field="baseline_order",
        label="baseline Decision",
    )
    candidate_decisions = _validate_arm_records(
        candidate_decision_records,
        records_by_query,
        index_order_field="candidate_order",
        label="candidate Decision",
    )
    if {
        query_id: record["split"]
        for query_id, record in baseline_decisions.items()
    } != {
        query_id: record["split"]
        for query_id, record in candidate_decisions.items()
    }:
        raise ValueError(
            "Baseline and candidate Decision captures must cover the same queries."
        )

    joined = []
    for embedding_record in embedding_records:
        query_id = embedding_record["query_id"]
        baseline_decision = baseline_decisions.get(query_id)
        candidate_decision = candidate_decisions.get(query_id)
        baseline_order = embedding_record["baseline_order"]
        candidate_order = embedding_record["candidate_order"]
        if embedding_record["split"] == split:
            if (len(baseline_order) >= 2) != (baseline_decision is not None):
                raise ValueError(
                    "Baseline Decision capture is required exactly when its "
                    "cosine ranking has at least two candidates."
                )
            if (len(candidate_order) >= 2) != (candidate_decision is not None):
                raise ValueError(
                    "Candidate Decision capture is required exactly when its "
                    "cosine ranking has at least two candidates."
                )

        systems = {
            "baseline_cosine": baseline_order,
            "candidate_cosine": candidate_order,
        }
        for prefix, decision, cosine_order in (
            ("baseline", baseline_decision, baseline_order),
            ("candidate", candidate_decision, candidate_order),
        ):
            for method, order_field in (
                ("noul", "decision_order"),
                ("choice", "choice_order"),
                ("score", "score_order"),
            ):
                systems[f"{prefix}_{method}"] = (
                    cosine_order
                    if decision is None or decision[order_field] is None
                    else decision[order_field]
                )

        joined.append(
            {
                "split": embedding_record["split"],
                "query_id": query_id,
                "judgments": embedding_record["judgments"],
                "systems": systems,
                "baseline_embedding_latency_ms": embedding_record[
                    "baseline_latency_ms"
                ],
                "candidate_embedding_latency_ms": embedding_record[
                    "candidate_latency_ms"
                ],
                "baseline_decision": baseline_decision,
                "candidate_decision": candidate_decision,
            }
        )

    selected = [record for record in joined if record["split"] == split]
    if not selected:
        raise ValueError(f"Evaluation dataset has no {split} records.")

    query_to_group = None
    if query_groups is not None:
        query_to_group = validate_query_groups(
            query_groups,
            dataset_id=embedding_dataset["experiment"]["dataset_id"],
            dataset_records=embedding_records,
        )
        query_to_group = {
            record["query_id"]: query_to_group[record["query_id"]]
            for record in selected
        }

    summary = _summarize_split(selected)
    if query_to_group is not None:
        summary["cluster_bootstrap"] = _paired_effect_bootstrap(
            selected,
            query_to_group,
            resamples=bootstrap_resamples,
            seed=bootstrap_seed,
        )
    return {
        "schema": REPORT_SCHEMA,
        "experiment": experiment,
        "evaluation_scope": f"{split}_only",
        "splits": {split: summary},
    }


def freeze_model_ablation_development(
    datasets,
    report,
    input_sha256,
    state_directory,
    *,
    query_groups=None,
    bootstrap_resamples=DEFAULT_BOOTSTRAP_RESAMPLES,
    bootstrap_seed=DEFAULT_BOOTSTRAP_SEED,
):
    """Bind reviewed development inputs and report before held-out evaluation."""
    records = _require_single_split(datasets, "development")
    _validate_governance_inputs(
        report,
        input_sha256,
        query_groups,
        expected_split="development",
    )
    marker = {
        "schema": DEVELOPMENT_FREEZE_SCHEMA,
        "dataset_id": report["experiment"]["dataset_id"],
        "experiment": report["experiment"],
        "input_sha256": input_sha256,
        "development_report_sha256": _sha256_json(report),
        "development_query_id_sha256": sorted(
            hashlib.sha256(record["query_id"].encode("utf-8")).hexdigest()
            for record in records
        ),
        "evaluation_config": _evaluation_config(
            query_groups,
            bootstrap_resamples,
            bootstrap_seed,
        ),
        "operator_confirmation": "FREEZE DEVELOPMENT",
        "frozen_at_utc": _utc_now(),
    }
    directory = _validate_state_directory(state_directory)
    marker_path, _ = _state_paths(directory, marker["dataset_id"])
    if marker_path.exists():
        existing = _read_json_artifact(marker_path)
        expected = dict(marker)
        expected["frozen_at_utc"] = existing.get("frozen_at_utc")
        if existing != expected:
            raise ValueError("Existing development freeze does not match.")
        return marker_path
    try:
        write_new_child_bytes_atomically(
            str(directory),
            marker_path.name,
            _canonical_json(marker) + b"\n",
        )
    except FileExistsError:
        existing = _read_json_artifact(marker_path)
        expected = dict(marker)
        expected["frozen_at_utc"] = existing.get("frozen_at_utc")
        if existing != expected:
            raise ValueError("Existing development freeze does not match.")
    return marker_path


def consume_model_ablation_held_out(
    datasets,
    report,
    input_sha256,
    state_directory,
    *,
    query_groups=None,
    bootstrap_resamples=DEFAULT_BOOTSTRAP_RESAMPLES,
    bootstrap_seed=DEFAULT_BOOTSTRAP_SEED,
):
    """Persist one content-free held-out result and refuse repeat evaluation."""
    records = _require_single_split(datasets, "held_out")
    _validate_governance_inputs(
        report,
        input_sha256,
        query_groups,
        expected_split="held_out",
    )
    experiment = report["experiment"]
    directory = _validate_state_directory(state_directory)
    freeze_path, result_path = _state_paths(directory, experiment["dataset_id"])
    if not freeze_path.is_file():
        raise ValueError("A matching development freeze is required.")
    freeze_bytes, freeze = _read_json_artifact_with_bytes(freeze_path)
    expected_config = _evaluation_config(
        query_groups,
        bootstrap_resamples,
        bootstrap_seed,
    )
    _validate_freeze_marker(freeze, experiment, expected_config)
    held_out_ids = {
        hashlib.sha256(record["query_id"].encode("utf-8")).hexdigest()
        for record in records
    }
    if held_out_ids.intersection(freeze["development_query_id_sha256"]):
        raise ValueError("Development and held-out query IDs must not overlap.")
    if result_path.exists():
        raise ValueError("Held-out evaluation was already consumed.")

    artifact = {
        "schema": HELD_OUT_RESULT_SCHEMA,
        "dataset_id": experiment["dataset_id"],
        "development_freeze_sha256": hashlib.sha256(freeze_bytes).hexdigest(),
        "input_sha256": input_sha256,
        "held_out_report_sha256": _sha256_json(report),
        "evaluation_config": expected_config,
        "operator_confirmation": "RUN HELD_OUT ONCE",
        "executed_at_utc": _utc_now(),
        "report": report,
    }
    try:
        write_new_child_bytes_atomically(
            str(directory),
            result_path.name,
            _canonical_json(artifact) + b"\n",
        )
    except FileExistsError as exc:
        raise ValueError("Held-out evaluation was already consumed.") from exc
    return result_path


def _require_single_split(datasets, split):
    if not isinstance(datasets, (tuple, list)) or len(datasets) != 3:
        raise ValueError("Three evaluation datasets are required.")
    validated = (
        validate_embedding_dataset(datasets[0]),
        validate_decision_dataset(datasets[1]),
        validate_decision_dataset(datasets[2]),
    )
    records = []
    for dataset_records in validated:
        if not dataset_records or any(
            record["split"] != split for record in dataset_records
        ):
            raise ValueError(
                f"Freeze and held-out operations require {split}-only inputs."
            )
    records.extend(validated[0])
    return records


def _validate_governance_inputs(
    report,
    input_sha256,
    query_groups,
    *,
    expected_split,
):
    report_splits = report.get("splits") if isinstance(report, dict) else None
    if (
        not isinstance(report, dict)
        or report.get("schema") != REPORT_SCHEMA
        or not isinstance(report.get("experiment"), dict)
        or not isinstance(report["experiment"].get("dataset_id"), str)
        or report.get("evaluation_scope") != f"{expected_split}_only"
        or not isinstance(report_splits, dict)
        or set(report_splits) != {expected_split}
    ):
        raise ValueError("Evaluation report identity is invalid.")
    required_hashes = {
        "embedding",
        "baseline_decision",
        "candidate_decision",
        "query_groups",
    }
    if not isinstance(input_sha256, dict) or set(input_sha256) != required_hashes:
        raise ValueError("Evaluation input digests are invalid.")
    for key, value in input_sha256.items():
        if key == "query_groups" and value is None:
            continue
        if (
            not isinstance(value, str)
            or len(value) != 64
            or any(character not in "0123456789abcdef" for character in value)
        ):
            raise ValueError("Evaluation input digests are invalid.")
    if (query_groups is None) != (input_sha256["query_groups"] is None):
        raise ValueError("Query-group digest does not match the supplied data.")
    if query_groups is not None and not isinstance(query_groups, dict):
        raise ValueError("Query-group data is invalid.")
    if query_groups is not None and (
        not isinstance(query_groups.get("records"), list)
        or not query_groups["records"]
        or any(
            not isinstance(record, dict)
            or record.get("split") != expected_split
            for record in query_groups["records"]
        )
    ):
        raise ValueError(
            f"Freeze and held-out operations require {expected_split}-only query groups."
        )


def _evaluation_config(query_groups, bootstrap_resamples, bootstrap_seed):
    grouping_policy_id = None
    if query_groups is not None:
        experiment = query_groups.get("experiment")
        if not isinstance(experiment, dict):
            raise ValueError("Query-group experiment is invalid.")
        grouping_policy_id = experiment.get("grouping_policy_id")
        if not isinstance(grouping_policy_id, str):
            raise ValueError("Query-group policy identity is invalid.")
    return {
        "grouping_policy_id": grouping_policy_id,
        "bootstrap_resamples": bootstrap_resamples,
        "bootstrap_seed": bootstrap_seed,
    }


def _validate_freeze_marker(marker, experiment, evaluation_config):
    required_fields = {
        "schema",
        "dataset_id",
        "experiment",
        "input_sha256",
        "development_report_sha256",
        "development_query_id_sha256",
        "evaluation_config",
        "operator_confirmation",
        "frozen_at_utc",
    }
    if (
        not isinstance(marker, dict)
        or set(marker) != required_fields
        or marker.get("schema") != DEVELOPMENT_FREEZE_SCHEMA
        or marker.get("dataset_id") != experiment["dataset_id"]
        or marker.get("experiment") != experiment
        or marker.get("evaluation_config") != evaluation_config
        or marker.get("operator_confirmation") != "FREEZE DEVELOPMENT"
        or not _valid_sha256(marker.get("development_report_sha256"))
        or not isinstance(marker.get("development_query_id_sha256"), list)
        or not marker["development_query_id_sha256"]
        or any(
            not _valid_sha256(value)
            for value in marker["development_query_id_sha256"]
        )
        or len(set(marker["development_query_id_sha256"]))
        != len(marker["development_query_id_sha256"])
        or not isinstance(marker.get("input_sha256"), dict)
        or set(marker["input_sha256"])
        != {
            "embedding",
            "baseline_decision",
            "candidate_decision",
            "query_groups",
        }
        or any(
            not _valid_sha256(marker["input_sha256"][key])
            for key in (
                "embedding",
                "baseline_decision",
                "candidate_decision",
            )
        )
        or (
            marker["input_sha256"]["query_groups"] is not None
            and not _valid_sha256(marker["input_sha256"]["query_groups"])
        )
        or not isinstance(marker.get("frozen_at_utc"), str)
    ):
        raise ValueError("Development freeze identity does not match.")


def _state_paths(directory, dataset_id):
    dataset_digest = hashlib.sha256(dataset_id.encode("utf-8")).hexdigest()[:16]
    stem = f"tm-model-ablation-{dataset_digest}"
    freeze = resolve_child_path(
        str(directory),
        f"{stem}.development-freeze.json",
        allow_missing=True,
    )
    result = resolve_child_path(
        str(directory),
        f"{stem}.held-out-result.json",
        allow_missing=True,
    )
    return freeze, result


def _validate_state_directory(state_directory):
    candidate = Path(state_directory)
    is_junction = getattr(candidate, "is_junction", None)
    if (
        not candidate.is_absolute()
        or candidate.is_symlink()
        or (callable(is_junction) and is_junction())
        or not candidate.is_dir()
    ):
        raise ValueError("State directory must be an existing non-linked directory.")
    directory = candidate.resolve(strict=True)
    repository = Path(__file__).resolve().parent
    try:
        common = os.path.commonpath(
            (os.path.normcase(str(repository)), os.path.normcase(str(directory)))
        )
    except ValueError:
        common = ""
    if common == os.path.normcase(str(repository)):
        raise ValueError("State directory must be outside the repository.")
    return directory


def _read_json_artifact(path):
    return _read_json_artifact_with_bytes(path)[1]


def _read_json_artifact_with_bytes(path):
    is_junction = getattr(path, "is_junction", None)
    if (
        path.is_symlink()
        or (callable(is_junction) and is_junction())
        or not path.is_file()
    ):
        raise ValueError("Evaluation state artifact is not a regular file.")
    with open_regular_file(path, binary=True) as stream:
        payload = stream.read()
    decoded = json.loads(
        payload.decode("utf-8"),
        object_pairs_hook=_reject_duplicate_json_keys,
    )
    return payload, decoded


def _reject_duplicate_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Evaluation state artifact has duplicate fields.")
        result[key] = value
    return result


def _canonical_json(payload):
    return json.dumps(
        payload,
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _sha256_json(payload):
    return hashlib.sha256(_canonical_json(payload)).hexdigest()


def _valid_sha256(value):
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00",
        "Z",
    )


def _validate_experiments(embedding, baseline_decision, candidate_decision):
    if (
        embedding["dataset_id"] != baseline_decision["dataset_id"]
        or embedding["dataset_id"] != candidate_decision["dataset_id"]
    ):
        raise ValueError("Evaluation files must belong to the same dataset.")
    if (
        embedding["baseline_index_id"]
        != baseline_decision["cosine_index_id"]
        or embedding["candidate_index_id"]
        != candidate_decision["cosine_index_id"]
    ):
        raise ValueError(
            "Decision captures must match their corresponding embedding indexes."
        )
    decision_fields = {
        "dataset_id",
        "decision_model_id",
        "decision_policy_id",
        "choice_policy_id",
        "score_policy_id",
        "minimum_useful_score",
        "minimum_score_margin",
    }
    if any(
        baseline_decision[field] != candidate_decision[field]
        for field in decision_fields
    ):
        raise ValueError(
            "Baseline and candidate Decision captures must use the same "
            "model and frozen policies."
        )
    return {
        "dataset_id": embedding["dataset_id"],
        "baseline_index_id": embedding["baseline_index_id"],
        "candidate_index_id": embedding["candidate_index_id"],
        "baseline_embedding_identity": dict(
            embedding["baseline_embedding_identity"]
        ),
        "candidate_embedding_identity": dict(
            embedding["candidate_embedding_identity"]
        ),
        **{
            field: baseline_decision[field]
            for field in sorted(decision_fields - {"dataset_id"})
        },
    }


def _validate_arm_records(
    decision_records,
    embedding_by_query,
    *,
    index_order_field,
    label,
):
    normalized = {}
    for record in decision_records:
        query_id = record["query_id"]
        embedding_record = embedding_by_query.get(query_id)
        if embedding_record is None:
            raise ValueError(f"{label} capture contains an unknown query.")
        expected_order = embedding_record[index_order_field]
        if (
            record["split"] != embedding_record["split"]
            or record["cosine_order"] != expected_order
            or set(record["candidate_ids"]) != set(expected_order)
            or record["judgments"]
            != {
                candidate_id: embedding_record["judgments"][candidate_id]
                for candidate_id in record["candidate_ids"]
            }
        ):
            raise ValueError(
                f"{label} capture does not match its embedding ranking "
                "and judgments."
            )
        if record["query_id"] in normalized:
            raise ValueError(f"{label} capture repeats a query.")
        normalized[query_id] = record
    return normalized


def _summarize_split(records):
    systems = {}
    for system_name in records[0]["systems"]:
        system_orders = [record["systems"][system_name] for record in records]
        rankings = {}
        for dimension, accepts in _DIMENSIONS.items():
            rankings[dimension] = _ranking_metrics(
                records,
                system_orders,
                accepts,
            )
        systems[system_name] = {"rankings": rankings}

    effects = _paired_effects(records)
    for prefix, decision_field in (
        ("baseline", "baseline_decision"),
        ("candidate", "candidate_decision"),
    ):
        systems[f"{prefix}_noul"]["status_counts"] = _status_counts(
            records,
            decision_field,
            "decision_status",
            _DECISION_STATUSES,
        )
        systems[f"{prefix}_noul"]["fallback_query_count"] = _fallback_count(
            records,
            decision_field,
            "decision_order",
        )
        systems[f"{prefix}_choice"]["status_counts"] = _status_counts(
            records,
            decision_field,
            "choice_status",
            _CHOICE_STATUSES,
        )
        systems[f"{prefix}_choice"]["fallback_query_count"] = _fallback_count(
            records,
            decision_field,
            "choice_order",
            empty_is_abstention=True,
        )
        systems[f"{prefix}_score"]["status_counts"] = _status_counts(
            records,
            decision_field,
            "score_status",
            _SCORE_STATUSES,
        )
        systems[f"{prefix}_score"]["fallback_query_count"] = _fallback_count(
            records,
            decision_field,
            "score_order",
        )

    return {
        "query_count": len(records),
        "systems": systems,
        "paired_effects": effects,
        "decision_requests": {
            "baseline_embedding": _decision_telemetry(
                records,
                "baseline_decision",
            ),
            "candidate_embedding": _decision_telemetry(
                records,
                "candidate_decision",
            ),
        },
        "query_latency_ms": _combined_latency(records),
    }


def _ranking_metrics(records, orders, accepts):
    top1 = []
    hits = {cutoff: [] for cutoff in _RANK_CUTOFFS}
    reciprocal_ranks = {cutoff: [] for cutoff in _RANK_CUTOFFS}
    for record, order in zip(records, orders):
        judgments = record["judgments"]
        first_rank = next(
            (
                rank
                for rank, candidate_id in enumerate(order, start=1)
                if accepts(judgments[candidate_id])
            ),
            None,
        )
        top1.append(
            bool(order) and accepts(judgments[order[0]])
        )
        for cutoff in _RANK_CUTOFFS:
            hits[cutoff].append(first_rank is not None and first_rank <= cutoff)
            reciprocal_ranks[cutoff].append(
                1 / first_rank
                if first_rank is not None and first_rank <= cutoff
                else 0.0
            )
    return {
        "top1_accuracy": _ratio(sum(top1), len(records)),
        **{
            f"hit_rate@{cutoff}": _ratio(
                sum(hits[cutoff]),
                len(records),
            )
            for cutoff in _RANK_CUTOFFS
        },
        **{
            f"mrr@{cutoff}": _ratio(
                math.fsum(reciprocal_ranks[cutoff]),
                len(records),
            )
            for cutoff in _RANK_CUTOFFS
        },
    }


def _paired_effects(records):
    top1 = {}
    for dimension, accepts in _DIMENSIONS.items():
        top1[dimension] = {
            system: {
                record["query_id"]: float(
                    bool(record["systems"][system])
                    and accepts(
                        record["judgments"][
                            record["systems"][system][0]
                        ]
                    )
                )
                for record in records
            }
            for system in records[0]["systems"]
        }

    embedding_effects = {}
    decision_effects = {}
    interactions = {}
    for dimension, systems in top1.items():
        embedding_effects[dimension] = {
            method: _effect_summary(
                records,
                systems[f"candidate_{method}"],
                systems[f"baseline_{method}"],
            )
            for method in _METHODS
        }
        decision_effects[dimension] = {
            index: {
                method: _effect_summary(
                    records,
                    systems[f"{index}_{method}"],
                    systems[f"{index}_cosine"],
                )
                for method in ("noul", "choice", "score")
            }
            for index in ("baseline", "candidate")
        }
        interactions[dimension] = {
            method: _interaction_summary(
                records,
                systems,
                method,
            )
            for method in ("noul", "choice", "score")
        }
    return {
        "candidate_embedding_minus_baseline_by_method": embedding_effects,
        "decision_method_minus_cosine_by_embedding": decision_effects,
        "embedding_decision_interaction": interactions,
    }


def _effect_summary(records, positive, negative):
    deltas = [
        positive[record["query_id"]] - negative[record["query_id"]]
        for record in records
    ]
    return {
        "estimate": round(math.fsum(deltas) / len(deltas), 6),
        "query_count": len(deltas),
    }


def _interaction_summary(records, systems, method):
    deltas = []
    for record in records:
        query_id = record["query_id"]
        baseline_delta = (
            systems[f"baseline_{method}"][query_id]
            - systems["baseline_cosine"][query_id]
        )
        candidate_delta = (
            systems[f"candidate_{method}"][query_id]
            - systems["candidate_cosine"][query_id]
        )
        deltas.append(candidate_delta - baseline_delta)
    return {
        "estimate": round(math.fsum(deltas) / len(deltas), 6),
        "query_count": len(deltas),
    }


def _paired_effect_bootstrap(records, query_to_group, *, resamples, seed):
    metrics = {}
    names = {}
    for dimension, accepts in _DIMENSIONS.items():
        for method in _METHODS:
            key = f"m{len(names)}"
            names[key] = (
                "candidate_embedding_minus_baseline_by_method",
                dimension,
                method,
            )
            metrics[key] = {
                record["query_id"]: (
                    _is_usable(record, f"candidate_{method}", accepts)
                    - _is_usable(record, f"baseline_{method}", accepts)
                )
                for record in records
            }
        for index in ("baseline", "candidate"):
            for method in ("noul", "choice", "score"):
                key = f"m{len(names)}"
                names[key] = (
                    "decision_method_minus_cosine_by_embedding",
                    dimension,
                    index,
                    method,
                )
                metrics[key] = {
                    record["query_id"]: (
                        _is_usable(record, f"{index}_{method}", accepts)
                        - _is_usable(record, f"{index}_cosine", accepts)
                    )
                    for record in records
                }
        for method in ("noul", "choice", "score"):
            key = f"m{len(names)}"
            names[key] = (
                "embedding_decision_interaction",
                dimension,
                method,
            )
            metrics[key] = {
                record["query_id"]: (
                    _is_usable(record, f"candidate_{method}", accepts)
                    - _is_usable(record, "candidate_cosine", accepts)
                    - _is_usable(record, f"baseline_{method}", accepts)
                    + _is_usable(record, "baseline_cosine", accepts)
                )
                for record in records
            }

    sampled = query_weighted_cluster_bootstrap(
        query_to_group,
        metrics,
        resamples=resamples,
        seed=seed,
    )
    results = {}
    for key, path in names.items():
        value = sampled["metrics"][key]
        cursor = results.setdefault(path[0], {}).setdefault(path[1], {})
        for part in path[2:-1]:
            cursor = cursor.setdefault(part, {})
        cursor[path[-1]] = value
    return sampled | {"metrics": results}


def _is_usable(record, system, accepts):
    order = record["systems"][system]
    return float(bool(order) and accepts(record["judgments"][order[0]]))


def _status_counts(records, decision_field, status_field, statuses):
    counts = {status: 0 for status in statuses}
    for record in records:
        decision = record[decision_field]
        status = (
            decision[status_field]
            if decision is not None
            else "not_requested"
        )
        counts[status] += 1
    return counts


def _fallback_count(
    records,
    decision_field,
    order_field,
    *,
    empty_is_abstention=False,
):
    count = 0
    for record in records:
        decision = record[decision_field]
        if decision is None or decision[order_field] is None:
            count += 1
        elif empty_is_abstention and not decision[order_field]:
            continue
    return count


def _decision_telemetry(records, decision_field):
    captures = [
        record[decision_field]
        for record in records
        if record[decision_field] is not None
    ]
    attempted = [record for record in captures if record["request_count"] == 1]
    input_samples = [
        record["provider_input_tokens"]
        for record in attempted
        if record["provider_input_tokens"] is not None
    ]
    cached_samples = [
        record["provider_cached_input_tokens"]
        for record in attempted
        if record["provider_cached_input_tokens"] is not None
    ]
    costs = {}
    cost_samples = [
        record["reported_cost"]
        for record in attempted
        if record["reported_cost"] is not None
    ]
    for item in cost_samples:
        currency = item["currency"]
        costs[currency] = costs.get(currency, 0.0) + item["amount"]
    latency_samples = [
        record["latency_ms"]
        for record in attempted
        if record["latency_ms"] is not None
    ]
    return {
        "query_count": len(records),
        "request_count": sum(record["request_count"] for record in captures),
        "latency_ms": _latency_summary(latency_samples),
        "provider_input_tokens_complete": (
            bool(attempted) and len(input_samples) == len(attempted)
        ),
        "provider_input_token_total": sum(input_samples),
        "provider_input_token_observation_count": len(input_samples),
        "provider_cached_input_tokens_complete": (
            bool(attempted) and len(cached_samples) == len(attempted)
        ),
        "provider_cached_input_token_total": sum(cached_samples),
        "provider_cached_input_token_observation_count": len(cached_samples),
        "reported_cost_complete": (
            bool(attempted) and len(cost_samples) == len(attempted)
        ),
        "reported_cost_totals": {
            currency: round(amount, 8)
            for currency, amount in sorted(costs.items())
        },
        "cost_observation_count": len(cost_samples),
    }


def _combined_latency(records):
    summaries = {}
    for method in _METHODS:
        deltas = []
        baseline_values = []
        candidate_values = []
        for record in records:
            baseline = _combined_query_latency(
                record["baseline_embedding_latency_ms"],
                record["baseline_decision"],
                method,
            )
            candidate = _combined_query_latency(
                record["candidate_embedding_latency_ms"],
                record["candidate_decision"],
                method,
            )
            if baseline is not None:
                baseline_values.append(baseline)
            if candidate is not None:
                candidate_values.append(candidate)
            if baseline is not None and candidate is not None:
                deltas.append(candidate - baseline)
        summaries[method] = {
            "baseline_embedding_ms": _latency_summary(baseline_values),
            "candidate_embedding_ms": _latency_summary(candidate_values),
            "candidate_minus_baseline_paired_ms": _latency_summary(deltas),
            "paired_observation_count": len(deltas),
        }
    return summaries


def _combined_query_latency(embedding_latency, decision, method):
    if embedding_latency is None:
        return None
    if method == "cosine" or decision is None or decision["request_count"] == 0:
        return embedding_latency
    if decision["latency_ms"] is None:
        return None
    return embedding_latency + decision["latency_ms"]


def _latency_summary(values):
    return {
        "mean": _mean(values),
        "p50": _percentile(values, 0.5),
        "p95": _percentile(values, 0.95),
        "observation_count": len(values),
    }


def _mean(values):
    return round(math.fsum(values) / len(values), 6) if values else None


def _percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return round(
        ordered[lower] * (1 - weight) + ordered[upper] * weight,
        6,
    )


def _ratio(numerator, denominator):
    return round(numerator / denominator, 6) if denominator else None
