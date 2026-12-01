"""Offline metrics for reviewed translation-memory Decision experiments."""

from datetime import datetime, timezone
import math
import re

from gemini_decision import (
    is_valid_noul_yes_probability,
    noul_confidence_matches_probability,
)
from tm_reusability_rubric import (
    TM_REUSABILITY_SCORE_LABEL_SCHEMA,
    TM_REUSABILITY_SCORE_POLICY_ID,
)
from tm_evaluation_statistics import (
    DEFAULT_BOOTSTRAP_RESAMPLES,
    DEFAULT_BOOTSTRAP_SEED,
    query_weighted_cluster_bootstrap,
    validate_query_groups,
)


DATASET_SCHEMA = "translatorai.tm-decision-gold.v5"
DATASET_SCHEMA_WITH_CACHED_USAGE = "translatorai.tm-decision-gold.v6"
REPORT_SCHEMA = "translatorai.tm-decision-report.v3"
REPORT_SCHEMA_WITH_HUMAN_SCORE_LABELS = "translatorai.tm-decision-report.v4"
REPORT_SCHEMA_WITH_QUERY_GROUPS = "translatorai.tm-decision-report.v5"
REPORT_SCHEMA_WITH_HUMAN_LABELS_AND_QUERY_GROUPS = (
    "translatorai.tm-decision-report.v6"
)
REPORT_SCHEMA_WITH_CACHED_USAGE = "translatorai.tm-decision-report.v7"
REPORT_SCHEMA_WITH_CACHED_USAGE_AND_HUMAN_LABELS = (
    "translatorai.tm-decision-report.v8"
)
REPORT_SCHEMA_WITH_CACHED_USAGE_AND_QUERY_GROUPS = (
    "translatorai.tm-decision-report.v9"
)
REPORT_SCHEMA_WITH_CACHED_USAGE_AND_HUMAN_LABELS_AND_QUERY_GROUPS = (
    "translatorai.tm-decision-report.v10"
)
LABEL_AGREEMENT_REPORT_SCHEMA = "translatorai.tm-decision-label-agreement.v1"
LABEL_REVIEW_RECEIPT_SCHEMA = "translatorai.tm-decision-label-review.v1"
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_CURRENCY = re.compile(r"[A-Z]{3}\Z")
_SPLITS = {"development", "held_out"}
_REQUEST_STATUSES = {
    "not_requested",
    "promoted",
    "unchanged",
    "uncertain",
    "prompt_blocked",
    "invalid_response",
    "request_error",
}
_CHOICE_STATUSES = {
    "not_requested",
    "promoted",
    "unchanged",
    "uncertain",
    "no_usable_candidate",
    "prompt_blocked",
    "invalid_response",
    "request_error",
}
_SCORE_STATUSES = {
    "not_requested",
    "valid",
    "prompt_blocked",
    "invalid_response",
    "request_error",
}
_SCORE_LEVEL_COUNT = 5
_MAX_LABEL_RECORDS = 100
_SCORE_FIELDS = {
    "relevance_yes_probability",
    "relevance_confidence",
    "translation_faithful_yes_probability",
    "translation_faithful_confidence",
}
_RANK_CUTOFFS = (1, 3, 5, 8)
_MAX_CANDIDATES = 8
_MAX_SWEEP_POLICIES = 32


def reject_duplicate_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Evaluation data contains a duplicate JSON field.")
        result[key] = value
    return result


def validate_dataset(dataset):
    _require_fields(
        dataset,
        {"schema", "experiment", "records"},
        "dataset",
    )
    schema = dataset["schema"]
    if schema not in {DATASET_SCHEMA, DATASET_SCHEMA_WITH_CACHED_USAGE}:
        raise ValueError("Evaluation dataset schema is unsupported.")
    experiment = dataset["experiment"]
    _require_fields(
        experiment,
        {
            "dataset_id",
            "decision_model_id",
            "decision_policy_id",
            "choice_policy_id",
            "score_policy_id",
            "cosine_index_id",
            "minimum_useful_score",
            "minimum_score_margin",
        },
        "experiment",
    )
    for field in (
        "dataset_id",
        "decision_model_id",
        "decision_policy_id",
        "choice_policy_id",
        "score_policy_id",
        "cosine_index_id",
    ):
        value = experiment[field]
        _identifier(value, f"experiment {field}")
    minimum_useful_score = _finite_probability(
        experiment["minimum_useful_score"],
        "experiment minimum_useful_score",
    )
    minimum_score_margin = _finite_probability(
        experiment["minimum_score_margin"],
        "experiment minimum_score_margin",
    )
    if not isinstance(dataset["records"], list) or not dataset["records"]:
        raise ValueError("Evaluation dataset must contain records.")

    validated = []
    seen_queries = set()
    for index, record in enumerate(dataset["records"], start=1):
        label = f"record {index}"
        record_fields = {
            "split",
            "query_id",
            "candidate_ids",
            "cosine_order",
            "decision_order",
            "decision_status",
            "decision_scores",
            "choice_status",
            "choice_order",
            "choice_probabilities",
            "choice_none_probability",
            "choice_confidence",
            "score_status",
            "score_order",
            "score_values",
            "judgments",
            "request_count",
            "latency_ms",
            "provider_input_tokens",
            "reported_cost",
        }
        if schema == DATASET_SCHEMA_WITH_CACHED_USAGE:
            record_fields.add("provider_cached_input_tokens")
        _require_fields(record, record_fields, label)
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
            or not 2 <= len(candidate_ids) <= _MAX_CANDIDATES
        ):
            raise ValueError(f"{label} must contain 2 to 8 candidate IDs.")
        candidate_ids = [
            _identifier(value, f"{label} candidate ID")
            for value in candidate_ids
        ]
        if len(set(candidate_ids)) != len(candidate_ids):
            raise ValueError(f"{label} repeats a candidate ID.")

        cosine_order = _ranking(
            record["cosine_order"],
            candidate_ids,
            f"{label} cosine_order",
        )
        decision_order = record["decision_order"]
        if decision_order is not None:
            decision_order = _ranking(
                decision_order,
                candidate_ids,
                f"{label} decision_order",
            )
        decision_status = record["decision_status"]
        if (
            not isinstance(decision_status, str)
            or decision_status not in _REQUEST_STATUSES
        ):
            raise ValueError(f"{label} has an unsupported decision_status.")
        decision_scores = _validate_decision_scores(
            record["decision_scores"],
            candidate_ids,
            f"{label} decision_scores",
        )
        choice_status = record["choice_status"]
        if (
            not isinstance(choice_status, str)
            or choice_status not in _CHOICE_STATUSES
        ):
            raise ValueError(f"{label} has an unsupported choice_status.")
        choice_order = record["choice_order"]
        if choice_order == [] and choice_status == "no_usable_candidate":
            choice_order = []
        elif choice_order is not None:
            choice_order = _ranking(
                choice_order,
                candidate_ids,
                f"{label} choice_order",
            )
        choice_probabilities = _validate_choice_probabilities(
            record["choice_probabilities"],
            candidate_ids,
            f"{label} choice_probabilities",
        )
        choice_none_probability = record["choice_none_probability"]
        if choice_none_probability is not None:
            choice_none_probability = _finite_probability(
                choice_none_probability,
                f"{label} choice_none_probability",
            )
        choice_confidence = record["choice_confidence"]
        if choice_confidence is not None:
            choice_confidence = _finite_probability(
                choice_confidence,
                f"{label} choice_confidence",
            )
        choice_has_evidence = (
            choice_probabilities is not None
            and choice_none_probability is not None
            and choice_confidence is not None
        )
        if choice_status in {
            "promoted",
            "unchanged",
            "uncertain",
            "no_usable_candidate",
        }:
            if not choice_has_evidence:
                raise ValueError(
                    f"{label} must include numeric evidence for a valid choice response."
                )
            expected_choice_order, expected_choice_status = (
                _choice_order_for_policy(
                    cosine_order,
                    decision_scores,
                    choice_probabilities,
                    choice_none_probability,
                    choice_confidence,
                    minimum_useful_score,
                    minimum_score_margin,
                )
            )
            if (
                choice_status != expected_choice_status
                or choice_order != expected_choice_order
            ):
                raise ValueError(
                    f"{label} Choice outcome does not match its probabilities "
                    "and frozen thresholds."
                )
        elif (
            choice_order is not None
            or choice_probabilities is not None
            or choice_none_probability is not None
            or choice_confidence is not None
        ):
            raise ValueError(
                f"{label} cannot attach Choice evidence to an invalid or failed response."
            )
        score_status = record["score_status"]
        if (
            not isinstance(score_status, str)
            or score_status not in _SCORE_STATUSES
        ):
            raise ValueError(f"{label} has an unsupported score_status.")
        score_order = record["score_order"]
        score_values = _validate_score_values(
            record["score_values"],
            candidate_ids,
            f"{label} score_values",
        )
        if score_status == "valid":
            if score_values is None:
                raise ValueError(
                    f"{label} must include numeric evidence for a valid score response."
                )
            score_order = _ranking(
                score_order,
                candidate_ids,
                f"{label} score_order",
            )
            expected_score_order = _score_order_for_policy(
                cosine_order,
                score_values,
            )
            if score_order != expected_score_order:
                raise ValueError(
                    f"{label} score_order does not match its captured scores."
                )
        elif score_order is not None or score_values is not None:
            raise ValueError(
                f"{label} cannot attach score evidence to an invalid or failed response."
            )

        judgments = record["judgments"]
        if not isinstance(judgments, dict) or set(judgments) != set(candidate_ids):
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

        request_count = record["request_count"]
        if (
            isinstance(request_count, bool)
            or not isinstance(request_count, int)
            or request_count not in (0, 1)
        ):
            raise ValueError(f"{label} request_count must be 0 or 1.")
        latency_ms = record["latency_ms"]
        if latency_ms is not None:
            latency_ms = _finite_non_negative(
                latency_ms,
                f"{label} latency_ms",
            )
        provider_input_tokens = record["provider_input_tokens"]
        if provider_input_tokens is not None and (
            isinstance(provider_input_tokens, bool)
            or not isinstance(provider_input_tokens, int)
            or not 0 <= provider_input_tokens <= 2**63 - 1
        ):
            raise ValueError(
                f"{label} provider_input_tokens must be a non-negative integer."
            )
        provider_cached_input_tokens = (
            record.get("provider_cached_input_tokens")
            if schema == DATASET_SCHEMA_WITH_CACHED_USAGE
            else None
        )
        if provider_cached_input_tokens is not None and (
            isinstance(provider_cached_input_tokens, bool)
            or not isinstance(provider_cached_input_tokens, int)
            or not 0 <= provider_cached_input_tokens <= 2**63 - 1
            or (
                provider_input_tokens is not None
                and provider_cached_input_tokens > provider_input_tokens
            )
        ):
            raise ValueError(
                f"{label} provider_cached_input_tokens must be a non-negative "
                "integer no greater than provider_input_tokens when reported."
            )
        reported_cost = record["reported_cost"]
        if reported_cost is not None:
            _require_fields(
                reported_cost,
                {"amount", "currency"},
                f"{label} reported_cost",
            )
            currency = reported_cost["currency"]
            if not isinstance(currency, str) or not _CURRENCY.fullmatch(currency):
                raise ValueError(
                    f"{label} reported_cost currency must be a 3-letter code."
                )
            reported_cost = {
                "amount": _finite_non_negative(
                    reported_cost["amount"],
                    f"{label} reported_cost amount",
                ),
                "currency": currency,
            }
        if request_count == 0 and (
            decision_status != "not_requested"
            or decision_order is not None
            or decision_scores is not None
            or choice_status != "not_requested"
            or choice_order is not None
            or choice_probabilities is not None
            or choice_none_probability is not None
            or choice_confidence is not None
                or score_status != "not_requested"
                or score_order is not None
                or score_values is not None
            or latency_ms is not None
            or provider_input_tokens is not None
            or provider_cached_input_tokens is not None
            or reported_cost is not None
        ):
            raise ValueError(
                f"{label} cannot report Decision output or telemetry "
                "without a request."
            )
        if request_count == 1 and decision_status == "not_requested":
            raise ValueError(f"{label} cannot mark a request as not_requested.")
        if request_count == 1 and choice_status == "not_requested":
            raise ValueError(f"{label} cannot mark Choice as not_requested.")
        if request_count == 1 and score_status == "not_requested":
            raise ValueError(f"{label} cannot mark Score as not_requested.")
        if decision_status in {"promoted", "unchanged", "uncertain"}:
            if decision_scores is None:
                raise ValueError(
                    f"{label} must include numeric Decision evidence "
                    "for a valid response."
                )
            expected_order, expected_status = _decision_order_for_policy(
                cosine_order,
                decision_scores,
                minimum_useful_score,
                minimum_score_margin,
            )
            if (
                decision_status != expected_status
                or decision_order != expected_order
            ):
                raise ValueError(
                    f"{label} Decision outcome does not match its scores "
                    "and frozen thresholds."
                )
        elif decision_scores is not None or decision_order is not None:
            raise ValueError(
                f"{label} cannot attach Decision scores or ranking to "
                "an invalid or failed response."
            )

        validated.append(
            {
                "split": split,
                "query_id": query_id,
                "candidate_ids": candidate_ids,
                "cosine_order": cosine_order,
                "decision_order": decision_order,
                "decision_status": decision_status,
                "decision_scores": decision_scores,
                "choice_status": choice_status,
                "choice_order": choice_order,
                "choice_probabilities": choice_probabilities,
                "choice_none_probability": choice_none_probability,
                "choice_confidence": choice_confidence,
                "score_status": score_status,
                "score_order": score_order,
                "score_values": score_values,
                "judgments": normalized_judgments,
                "request_count": request_count,
                "latency_ms": latency_ms,
                "provider_input_tokens": provider_input_tokens,
                "provider_cached_input_tokens": provider_cached_input_tokens,
                "reported_cost": reported_cost,
            }
        )
    return validated


def evaluate_dataset(
    dataset,
    *,
    split="development",
    human_score_labels=None,
    query_groups=None,
    bootstrap_resamples=DEFAULT_BOOTSTRAP_RESAMPLES,
    bootstrap_seed=DEFAULT_BOOTSTRAP_SEED,
):
    """Return one split of aggregate metrics without exposing record IDs."""
    if split not in _SPLITS:
        raise ValueError("Evaluation split must be development or held_out.")
    records = validate_dataset(dataset)
    has_cached_usage = dataset["schema"] == DATASET_SCHEMA_WITH_CACHED_USAGE
    query_to_group = None
    if query_groups is not None:
        query_to_group = validate_query_groups(
            query_groups,
            dataset_id=dataset["experiment"]["dataset_id"],
            dataset_records=records,
        )
    records_by_split = {}
    for record in records:
        if record["split"] == split:
            records_by_split.setdefault(record["split"], []).append(record)
    if not records_by_split:
        raise ValueError(f"Evaluation dataset has no {split} records.")
    score_labels_by_query = None
    if human_score_labels is not None:
        score_labels_by_query = validate_human_score_labels(
            human_score_labels,
            dataset,
            split=split,
            gold_records=records_by_split[split],
        )
    summaries = {}
    for selected_split, split_records in sorted(records_by_split.items()):
        summary = _summarize_split(
            split_records,
            human_score_labels_by_query=score_labels_by_query,
            include_cached_usage=has_cached_usage,
        )
        if query_to_group is not None:
            summary["cluster_bootstrap"] = _decision_cluster_bootstrap(
                split_records,
                query_to_group,
                resamples=bootstrap_resamples,
                seed=bootstrap_seed,
            )
        summaries[selected_split] = summary

    return {
        "schema": _report_schema(
            has_human_labels=score_labels_by_query is not None,
            has_query_groups=query_to_group is not None,
            has_cached_usage=has_cached_usage,
        ),
        "experiment": dict(dataset["experiment"]),
        "evaluation_scope": f"{split}_only",
        "splits": summaries,
    }


def evaluate_development_policy_sweep(
    dataset,
    policies,
    *,
    human_score_labels=None,
    query_groups=None,
    bootstrap_resamples=DEFAULT_BOOTSTRAP_RESAMPLES,
    bootstrap_seed=DEFAULT_BOOTSTRAP_SEED,
):
    """Compare caller-selected thresholds on development data only."""
    records = validate_dataset(dataset)
    has_cached_usage = dataset["schema"] == DATASET_SCHEMA_WITH_CACHED_USAGE
    query_to_group = None
    if query_groups is not None:
        query_to_group = validate_query_groups(
            query_groups,
            dataset_id=dataset["experiment"]["dataset_id"],
            dataset_records=records,
        )
    if (
        not isinstance(policies, list)
        or not policies
        or len(policies) > _MAX_SWEEP_POLICIES
    ):
        raise ValueError(
            f"Policy sweep must contain 1 to {_MAX_SWEEP_POLICIES} policies."
        )
    normalized_policies = []
    seen_policies = set()
    for index, policy in enumerate(policies, start=1):
        _require_fields(
            policy,
            {"minimum_useful_score", "minimum_score_margin"},
            f"policy {index}",
        )
        normalized = {
            "minimum_useful_score": _finite_probability(
                policy["minimum_useful_score"],
                f"policy {index} minimum_useful_score",
            ),
            "minimum_score_margin": _finite_probability(
                policy["minimum_score_margin"],
                f"policy {index} minimum_score_margin",
            ),
        }
        key = (
            normalized["minimum_useful_score"],
            normalized["minimum_score_margin"],
        )
        if key in seen_policies:
            raise ValueError("Policy sweep repeats a threshold pair.")
        seen_policies.add(key)
        normalized_policies.append(normalized)

    development = [
        record for record in records if record["split"] == "development"
    ]
    if not development:
        raise ValueError("Policy sweep requires development records.")
    score_labels_by_query = None
    if human_score_labels is not None:
        score_labels_by_query = validate_human_score_labels(
            human_score_labels,
            dataset,
            split="development",
            gold_records=development,
        )
    evaluated = []
    for policy in normalized_policies:
        policy_records = []
        for record in development:
            if record["decision_scores"] is None:
                derived_order = None
                derived_status = record["decision_status"]
            else:
                derived_order, derived_status = _decision_order_for_policy(
                    record["cosine_order"],
                    record["decision_scores"],
                    policy["minimum_useful_score"],
                    policy["minimum_score_margin"],
                )
            policy_records.append(
                {
                    **record,
                    "decision_order": derived_order,
                    "decision_status": derived_status,
                }
            )
        metrics = _summarize_split(
            policy_records,
            human_score_labels_by_query=score_labels_by_query,
            include_cached_usage=has_cached_usage,
        )
        if query_to_group is not None:
            metrics["cluster_bootstrap"] = _decision_cluster_bootstrap(
                policy_records,
                query_to_group,
                resamples=bootstrap_resamples,
                seed=bootstrap_seed,
            )
        evaluated.append({**policy, "metrics": metrics})
    return {
        "schema": _report_schema(
            has_human_labels=score_labels_by_query is not None,
            has_query_groups=query_to_group is not None,
            has_cached_usage=has_cached_usage,
        ),
        "experiment": dict(dataset["experiment"]),
        "evaluation_scope": "development_only",
        "evaluation_mode": "offline_replay_of_captured_scores",
        "development_policies": evaluated,
    }


def _report_schema(*, has_human_labels, has_query_groups, has_cached_usage=False):
    if has_cached_usage and has_human_labels and has_query_groups:
        return REPORT_SCHEMA_WITH_CACHED_USAGE_AND_HUMAN_LABELS_AND_QUERY_GROUPS
    if has_cached_usage and has_query_groups:
        return REPORT_SCHEMA_WITH_CACHED_USAGE_AND_QUERY_GROUPS
    if has_cached_usage and has_human_labels:
        return REPORT_SCHEMA_WITH_CACHED_USAGE_AND_HUMAN_LABELS
    if has_cached_usage:
        return REPORT_SCHEMA_WITH_CACHED_USAGE
    if has_human_labels and has_query_groups:
        return REPORT_SCHEMA_WITH_HUMAN_LABELS_AND_QUERY_GROUPS
    if has_query_groups:
        return REPORT_SCHEMA_WITH_QUERY_GROUPS
    if has_human_labels:
        return REPORT_SCHEMA_WITH_HUMAN_SCORE_LABELS
    return REPORT_SCHEMA


def _decision_cluster_bootstrap(records, query_to_group, *, resamples, seed):
    metric_values = {
        "noul_vs_cosine_usable_top1_delta": {},
        "choice_vs_cosine_usable_top1_delta": {},
        "score_vs_cosine_usable_top1_delta": {},
        "decision_request_latency_ms": {},
    }
    for record in records:
        judgments = record["judgments"]

        def usable_top1(order):
            return bool(order) and (
                judgments[order[0]]["relevant"]
                and judgments[order[0]]["translation_faithful"]
            )

        cosine_usable = usable_top1(record["cosine_order"])
        decision_order = record["decision_order"] or record["cosine_order"]
        choice_order = (
            record["choice_order"]
            if record["choice_order"] is not None
            else record["cosine_order"]
        )
        score_order = (
            record["score_order"]
            if record["score_order"] is not None
            else record["cosine_order"]
        )
        query_id = record["query_id"]
        metric_values["noul_vs_cosine_usable_top1_delta"][query_id] = (
            float(usable_top1(decision_order)) - float(cosine_usable)
        )
        metric_values["choice_vs_cosine_usable_top1_delta"][query_id] = (
            float(usable_top1(choice_order)) - float(cosine_usable)
        )
        metric_values["score_vs_cosine_usable_top1_delta"][query_id] = (
            float(usable_top1(score_order)) - float(cosine_usable)
        )
        if record["latency_ms"] is not None:
            metric_values["decision_request_latency_ms"][query_id] = (
                record["latency_ms"]
            )
    return query_weighted_cluster_bootstrap(
        query_to_group,
        metric_values,
        resamples=resamples,
        seed=seed,
    )


def _summarize_split(
    records,
    *,
    human_score_labels_by_query=None,
    include_cached_usage=False,
):
    query_count = len(records)
    cosine_orders = [record["cosine_order"] for record in records]
    decision_orders = [
        record["decision_order"] or record["cosine_order"]
        for record in records
    ]
    choice_orders = [
        (
            record["choice_order"]
            if record["choice_order"] is not None
            else record["cosine_order"]
        )
        for record in records
    ]
    score_orders = [
        (
            record["score_order"]
            if record["score_order"] is not None
            else record["cosine_order"]
        )
        for record in records
    ]
    dimensions = {
        "relevance": lambda judgment: judgment["relevant"],
        "translation_faithful": lambda judgment: judgment["translation_faithful"],
        "usable": lambda judgment: (
            judgment["relevant"] and judgment["translation_faithful"]
        ),
    }
    rankings = {}
    for name, accepts in dimensions.items():
        cosine_hits = [
            _ranking_hits(record, order, accepts)
            for record, order in zip(records, cosine_orders)
        ]
        decision_hits = [
            _ranking_hits(record, order, accepts)
            for record, order in zip(records, decision_orders)
        ]
        choice_hits = [
            _ranking_hits(record, order, accepts)
            for record, order in zip(records, choice_orders)
        ]
        score_hits = [
            _ranking_hits(record, order, accepts)
            for record, order in zip(records, score_orders)
        ]
        rankings[name] = {
            "cosine": _ranking_metrics(cosine_hits, query_count),
            "decision": _ranking_metrics(decision_hits, query_count),
            "choice": _ranking_metrics(choice_hits, query_count),
            "score": _ranking_metrics(score_hits, query_count),
        }

    changed_top1 = 0
    beneficial_promotions = 0
    harmful_promotions = 0
    choice_changed_top1 = 0
    choice_beneficial_promotions = 0
    choice_harmful_promotions = 0
    score_changed_top1 = 0
    score_beneficial_promotions = 0
    score_harmful_promotions = 0
    usable = dimensions["usable"]
    for record, cosine_order, decision_order in zip(
        records,
        cosine_orders,
        decision_orders,
    ):
        cosine_top = cosine_order[0]
        decision_top = decision_order[0]
        if decision_top == cosine_top:
            continue
        changed_top1 += 1
        judgments = record["judgments"]
        cosine_is_acceptable = usable(judgments[cosine_top])
        decision_is_acceptable = usable(judgments[decision_top])
        if decision_is_acceptable and not cosine_is_acceptable:
            beneficial_promotions += 1
        elif cosine_is_acceptable and not decision_is_acceptable:
            harmful_promotions += 1
    for record, cosine_order, choice_order in zip(
        records,
        cosine_orders,
        choice_orders,
    ):
        cosine_top = cosine_order[0]
        choice_top = choice_order[0] if choice_order else None
        if choice_top == cosine_top:
            continue
        choice_changed_top1 += 1
        judgments = record["judgments"]
        cosine_is_acceptable = usable(judgments[cosine_top])
        choice_is_acceptable = (
            choice_top is not None and usable(judgments[choice_top])
        )
        if choice_is_acceptable and not cosine_is_acceptable:
            choice_beneficial_promotions += 1
        elif cosine_is_acceptable and not choice_is_acceptable:
            choice_harmful_promotions += 1
    for record, cosine_order, score_order in zip(
        records,
        cosine_orders,
        score_orders,
    ):
        cosine_top = cosine_order[0]
        score_top = score_order[0]
        if score_top == cosine_top:
            continue
        score_changed_top1 += 1
        judgments = record["judgments"]
        cosine_is_acceptable = usable(judgments[cosine_top])
        score_is_acceptable = usable(judgments[score_top])
        if score_is_acceptable and not cosine_is_acceptable:
            score_beneficial_promotions += 1
        elif cosine_is_acceptable and not score_is_acceptable:
            score_harmful_promotions += 1

    attempted = [record for record in records if record["request_count"] > 0]
    latency_samples = [
        record["latency_ms"]
        for record in attempted
        if record["latency_ms"] is not None
    ]
    cost_samples = [
        record["reported_cost"]
        for record in attempted
        if record["reported_cost"] is not None
    ]
    input_token_samples = [
        record["provider_input_tokens"]
        for record in attempted
        if record["provider_input_tokens"] is not None
    ]
    cached_input_token_samples = [
        record["provider_cached_input_tokens"]
        for record in attempted
        if record["provider_cached_input_tokens"] is not None
    ]
    costs_complete = bool(attempted) and len(cost_samples) == len(attempted)
    input_tokens_complete = (
        bool(attempted) and len(input_token_samples) == len(attempted)
    )
    cost_totals = {}
    for sample in cost_samples:
        currency = sample["currency"]
        cost_totals[currency] = cost_totals.get(currency, 0.0) + sample["amount"]
    score_probability_errors = []
    for record in records:
        if record["score_values"] is None:
            continue
        for candidate_id, value in record["score_values"].items():
            usable_probability = math.fsum(value["probabilities"][3:])
            usable_label = float(usable(record["judgments"][candidate_id]))
            score_probability_errors.append(
                (usable_probability - usable_label) ** 2
            )
    request_summary = {
        "query_count": len(attempted),
        "total_count": sum(record["request_count"] for record in records),
        "fallback_query_count": sum(
            record["decision_status"]
            in {
                "promoted",
                "unchanged",
                "uncertain",
                "prompt_blocked",
                "invalid_response",
                "request_error",
            }
            and record["decision_order"] is None
            for record in records
        ),
        "status_counts": {
            status: sum(
                record["decision_status"] == status for record in records
            )
            for status in sorted(_REQUEST_STATUSES)
        },
        "choice_fallback_query_count": sum(
            record["choice_order"] is None
            and record["choice_status"]
            in {
                "promoted",
                "unchanged",
                "uncertain",
                "prompt_blocked",
                "invalid_response",
                "request_error",
            }
            for record in records
        ),
        "choice_no_usable_candidate_count": sum(
            record["choice_status"] == "no_usable_candidate"
            for record in records
        ),
        "choice_status_counts": {
            status: sum(record["choice_status"] == status for record in records)
            for status in sorted(_CHOICE_STATUSES)
        },
        "score_fallback_query_count": sum(
            record["score_order"] is None
            for record in records
            if record["request_count"] == 1
        ),
        "score_status_counts": {
            status: sum(record["score_status"] == status for record in records)
            for status in sorted(_SCORE_STATUSES)
        },
        "mean_latency_ms": _mean(latency_samples),
        "p50_latency_ms": _percentile(latency_samples, 0.5),
        "p95_latency_ms": _percentile(latency_samples, 0.95),
        "latency_observation_count": len(latency_samples),
        "provider_input_tokens_complete": input_tokens_complete,
        "provider_input_token_total": sum(input_token_samples),
        "provider_input_token_observation_count": len(input_token_samples),
        "reported_cost_complete": costs_complete,
        "reported_cost_totals": {
            currency: round(amount, 8)
            for currency, amount in sorted(cost_totals.items())
        },
        "cost_observation_count": len(cost_samples),
    }
    if include_cached_usage:
        request_summary.update(
            {
                "provider_cached_input_tokens_complete": (
                    bool(attempted)
                    and len(cached_input_token_samples) == len(attempted)
                ),
                "provider_cached_input_token_total": sum(
                    cached_input_token_samples
                ),
                "provider_cached_input_token_observation_count": len(
                    cached_input_token_samples
                ),
            }
        )
    summary = {
        "query_count": query_count,
        "rankings": rankings,
        "usable_top1_accuracy_delta": round(
            rankings["usable"]["decision"]["top1_accuracy"]
            - rankings["usable"]["cosine"]["top1_accuracy"],
            6,
        ),
        "choice_usable_top1_accuracy_delta": round(
            rankings["usable"]["choice"]["top1_accuracy"]
            - rankings["usable"]["cosine"]["top1_accuracy"],
            6,
        ),
        "score_usable_top1_accuracy_delta": round(
            rankings["usable"]["score"]["top1_accuracy"]
            - rankings["usable"]["cosine"]["top1_accuracy"],
            6,
        ),
        "score_usable_probability_brier_score": (
            round(
                math.fsum(score_probability_errors)
                / len(score_probability_errors),
                6,
            )
            if score_probability_errors
            else None
        ),
        "score_usable_probability_observation_count": len(
            score_probability_errors
        ),
        "promotions": {
            "changed_top1_count": changed_top1,
            "beneficial_count": beneficial_promotions,
            "harmful_count": harmful_promotions,
            "harmful_rate_of_changed_top1": _ratio(
                harmful_promotions,
                changed_top1,
            ),
            "choice_changed_top1_count": choice_changed_top1,
            "choice_beneficial_count": choice_beneficial_promotions,
            "choice_harmful_count": choice_harmful_promotions,
            "choice_harmful_rate_of_changed_top1": _ratio(
                choice_harmful_promotions,
                choice_changed_top1,
            ),
            "score_changed_top1_count": score_changed_top1,
            "score_beneficial_count": score_beneficial_promotions,
            "score_harmful_count": score_harmful_promotions,
            "score_harmful_rate_of_changed_top1": _ratio(
                score_harmful_promotions,
                score_changed_top1,
            ),
        },
        "requests": request_summary,
    }
    if human_score_labels_by_query is not None:
        summary["human_reusability"] = _human_reusability_metrics(
            records,
            cosine_orders=cosine_orders,
            decision_orders=decision_orders,
            choice_orders=choice_orders,
            score_orders=score_orders,
            labels_by_query=human_score_labels_by_query,
        )
    return summary


def validate_human_score_labels(
    labels,
    dataset,
    *,
    split,
    gold_records,
):
    """Validate a blind ordinal-label sidecar against captured binary gold."""
    normalized = validate_human_score_labels_payload(labels, split=split)
    gold_experiment = dataset["experiment"]
    experiment = normalized["experiment"]
    if (
        experiment["dataset_id"] != gold_experiment["dataset_id"]
        or experiment["cosine_index_id"] != gold_experiment["cosine_index_id"]
        or normalized["score_policy_id"] != gold_experiment["score_policy_id"]
    ):
        raise ValueError("Human score labels do not match the captured experiment.")

    gold_by_query = {record["query_id"]: record for record in gold_records}
    labels_by_query = {}
    records = normalized["records"]
    if len(records) != len(gold_records):
        raise ValueError("Human score labels do not cover the selected split.")
    for record in records:
        query_id = record["query_id"]
        gold = gold_by_query.get(query_id)
        if gold is None:
            raise ValueError("Human score labels contain an unknown or duplicate query.")
        if record["candidate_ids"] != gold["candidate_ids"]:
            raise ValueError("Human score labels do not match candidate identities.")
        for candidate_id in record["candidate_ids"]:
            judgment = record["judgments"][candidate_id]
            if gold["judgments"][candidate_id] != {
                "relevant": judgment["relevant"],
                "translation_faithful": judgment["translation_faithful"],
            }:
                raise ValueError("Human score labels disagree with captured judgments.")
        labels_by_query[query_id] = record["judgments"]
    if set(labels_by_query) != set(gold_by_query):
        raise ValueError("Human score labels do not cover the selected split.")
    return labels_by_query


def validate_human_score_labels_payload(labels, *, split=None):
    """Validate a score-label sidecar without comparing it to model gold."""
    _require_fields(
        labels,
        {
            "schema",
            "experiment",
            "split",
            "labels_reviewed",
            "labeling_protocol_id",
            "score_policy_id",
            "label_review_receipt",
            "records",
        },
        "human score labels",
    )
    if labels["schema"] != TM_REUSABILITY_SCORE_LABEL_SCHEMA:
        raise ValueError("Human score label schema is unsupported.")
    if not isinstance(labels["split"], str) or labels["split"] not in _SPLITS or (
        split is not None and labels["split"] != split
    ):
        raise ValueError("Human score labels do not match the selected split.")
    if labels["labels_reviewed"] is not True:
        raise ValueError("Human score labels require an explicit review attestation.")
    _identifier(labels["labeling_protocol_id"], "labeling protocol ID")
    if labels["score_policy_id"] != TM_REUSABILITY_SCORE_POLICY_ID:
        raise ValueError("Human score labels use an unsupported score rubric.")

    experiment = labels["experiment"]
    _require_fields(
        experiment,
        {"dataset_id", "cosine_index_id"},
        "human score label experiment",
    )
    normalized_experiment = {
        field: _identifier(experiment[field], f"human score label {field}")
        for field in ("dataset_id", "cosine_index_id")
    }
    receipt = labels["label_review_receipt"]
    _require_fields(
        receipt,
        {
            "schema",
            "reviewer_label",
            "reviewed_at_utc",
            "worksheet_sha256",
            "judgment_count",
        },
        "human score label receipt",
    )
    if receipt["schema"] != LABEL_REVIEW_RECEIPT_SCHEMA:
        raise ValueError("Human score label receipt schema is unsupported.")
    _identifier(receipt["reviewer_label"], "reviewer label")
    timestamp = receipt["reviewed_at_utc"]
    if not isinstance(timestamp, str):
        raise ValueError("Human score label receipt timestamp must use UTC.")
    try:
        parsed_timestamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(
            "Human score label receipt timestamp must use UTC."
        ) from exc
    if (
        parsed_timestamp.tzinfo is None
        or parsed_timestamp.utcoffset() != timezone.utc.utcoffset(parsed_timestamp)
    ):
        raise ValueError("Human score label receipt timestamp must use UTC.")
    if (
        not isinstance(receipt["worksheet_sha256"], str)
        or not _SHA256.fullmatch(receipt["worksheet_sha256"])
        or isinstance(receipt["judgment_count"], bool)
        or not isinstance(receipt["judgment_count"], int)
    ):
        raise ValueError("Human score label receipt is invalid.")

    raw_records = labels["records"]
    if not isinstance(raw_records, list) or not 1 <= len(raw_records) <= _MAX_LABEL_RECORDS:
        raise ValueError("Human score labels do not cover the selected split.")
    labels_by_query = {}
    normalized_records = []
    candidate_count = 0
    for position, record in enumerate(raw_records, start=1):
        _require_fields(
            record,
            {"query_id", "candidate_ids", "judgments"},
            f"human score label record {position}",
        )
        query_id = _identifier(record["query_id"], "human score label query ID")
        if query_id in labels_by_query:
            raise ValueError("Human score labels contain an unknown or duplicate query.")
        candidate_ids = record["candidate_ids"]
        if (
            not isinstance(candidate_ids, list)
            or not 2 <= len(candidate_ids) <= _MAX_CANDIDATES
            or any(
                not isinstance(candidate_id, str)
                or not _IDENTIFIER.fullmatch(candidate_id)
                for candidate_id in candidate_ids
            )
            or len(set(candidate_ids)) != len(candidate_ids)
        ):
            raise ValueError("Human score label candidate identities are invalid.")
        judgments = record["judgments"]
        if not isinstance(judgments, dict) or set(judgments) != set(candidate_ids):
            raise ValueError("Human score label judgments do not match candidates.")
        normalized_scores = {}
        for candidate_id in candidate_ids:
            judgment = judgments[candidate_id]
            _require_fields(
                judgment,
                {"relevant", "translation_faithful", "reusability_score"},
                "human score label judgment",
            )
            relevant = judgment["relevant"]
            faithful = judgment["translation_faithful"]
            score = judgment["reusability_score"]
            if type(relevant) is not bool or type(faithful) is not bool:
                raise ValueError("Human score labels must preserve boolean judgments.")
            if (
                isinstance(score, bool)
                or not isinstance(score, int)
                or not 0 <= score <= 4
            ):
                raise ValueError("Human reusability scores must be integers from 0 to 4.")
            normalized_scores[candidate_id] = {
                "relevant": relevant,
                "translation_faithful": faithful,
                "reusability_score": score,
            }
        labels_by_query[query_id] = normalized_scores
        normalized_records.append(
            {
                "query_id": query_id,
                "candidate_ids": list(candidate_ids),
                "judgments": normalized_scores,
            }
        )
        candidate_count += len(candidate_ids)
    if receipt["judgment_count"] != candidate_count:
        raise ValueError("Human score label receipt is invalid.")
    return {
        "experiment": normalized_experiment,
        "split": labels["split"],
        "labeling_protocol_id": labels["labeling_protocol_id"],
        "score_policy_id": labels["score_policy_id"],
        "label_review_receipt": dict(receipt),
        "records": normalized_records,
        "labels_by_query": labels_by_query,
    }


def evaluate_human_label_agreement(first_labels, second_labels):
    """Compare two independent score-label sidecars without exposing IDs."""
    first = validate_human_score_labels_payload(first_labels)
    second = validate_human_score_labels_payload(second_labels)
    first_receipt = first["label_review_receipt"]
    second_receipt = second["label_review_receipt"]
    if first_receipt["reviewer_label"].casefold() == second_receipt[
        "reviewer_label"
    ].casefold():
        raise ValueError("Human label sidecars require distinct reviewer labels.")
    if (
        first["experiment"] != second["experiment"]
        or first["split"] != second["split"]
        or first["labeling_protocol_id"] != second["labeling_protocol_id"]
        or first["score_policy_id"] != second["score_policy_id"]
        or first_receipt["worksheet_sha256"] != second_receipt["worksheet_sha256"]
    ):
        raise ValueError("Human label sidecars do not describe the same worksheet.")

    first_by_query = first["labels_by_query"]
    second_by_query = second["labels_by_query"]
    if set(first_by_query) != set(second_by_query):
        raise ValueError("Human label sidecars do not cover the same queries.")

    values = {
        field: ([], [])
        for field in (
            "relevant",
            "translation_faithful",
            "usable",
            "reusability_score",
        )
    }
    for query_id, first_record in first_by_query.items():
        second_record = second_by_query[query_id]
        first_candidate_ids = list(first_record)
        if first_candidate_ids != list(second_record):
            raise ValueError("Human label sidecars do not match candidate identities.")
        for candidate_id in first_candidate_ids:
            first_judgment = first_record[candidate_id]
            second_judgment = second_record[candidate_id]
            for field in ("relevant", "translation_faithful", "reusability_score"):
                values[field][0].append(first_judgment[field])
                values[field][1].append(second_judgment[field])
            values["usable"][0].append(
                first_judgment["relevant"]
                and first_judgment["translation_faithful"]
            )
            values["usable"][1].append(
                second_judgment["relevant"]
                and second_judgment["translation_faithful"]
            )

    candidate_count = len(values["relevant"][0])
    agreement = {
        field: _agreement_metrics(
            first_values,
            second_values,
            category_count=5 if field == "reusability_score" else 2,
            ordinal=field == "reusability_score",
        )
        for field, (first_values, second_values) in values.items()
    }
    return {
        "schema": LABEL_AGREEMENT_REPORT_SCHEMA,
        "experiment": {
            **first["experiment"],
            "score_policy_id": first["score_policy_id"],
        },
        "split": first["split"],
        "query_count": len(first_by_query),
        "candidate_label_count": candidate_count,
        "agreement": agreement,
    }


def _agreement_metrics(first_values, second_values, *, category_count, ordinal):
    count = len(first_values)
    matrix = [[0] * category_count for _ in range(category_count)]
    exact_agreement = 0
    within_one_level = 0
    for first, second in zip(first_values, second_values):
        first_index = int(first)
        second_index = int(second)
        matrix[first_index][second_index] += 1
        exact_agreement += first_index == second_index
        within_one_level += abs(first_index - second_index) <= 1

    row_totals = [sum(row) for row in matrix]
    column_totals = [
        sum(matrix[row][column] for row in range(category_count))
        for column in range(category_count)
    ]
    expected_agreement = math.fsum(
        row_totals[index] * column_totals[index]
        for index in range(category_count)
    ) / (count * count)
    observed_agreement = exact_agreement / count
    if ordinal:
        observed_disagreement = math.fsum(
            matrix[first][second]
            * ((first - second) / (category_count - 1)) ** 2
            for first in range(category_count)
            for second in range(category_count)
        ) / count
        expected_disagreement = math.fsum(
            row_totals[first]
            * column_totals[second]
            * ((first - second) / (category_count - 1)) ** 2
            for first in range(category_count)
            for second in range(category_count)
        ) / (count * count)
        kappa = (
            1 - observed_disagreement / expected_disagreement
            if expected_disagreement
            else None
        )
        metrics = {
            "quadratic_weighted_kappa": (
                round(kappa, 6) if kappa is not None else None
            )
        }
        metrics["within_one_level_agreement_count"] = within_one_level
        metrics["within_one_level_agreement_rate"] = round(
            within_one_level / count,
            6,
        )
    else:
        kappa = (
            (observed_agreement - expected_agreement)
            / (1 - expected_agreement)
            if expected_agreement < 1
            else None
        )
        metrics = {"cohen_kappa": round(kappa, 6) if kappa is not None else None}
    return {
        "observation_count": count,
        "exact_agreement_count": exact_agreement,
        "disagreement_count": count - exact_agreement,
        "exact_agreement_rate": round(observed_agreement, 6),
        **metrics,
    }


def _human_reusability_metrics(
    records,
    *,
    cosine_orders,
    decision_orders,
    choice_orders,
    score_orders,
    labels_by_query,
):
    ranked_orders = {
        "cosine": cosine_orders,
        "decision": decision_orders,
        "choice": choice_orders,
        "score": score_orders,
    }
    cutoffs = (1, 3, 5, 8)
    ndcg_sums = {
        method: {cutoff: 0.0 for cutoff in cutoffs}
        for method in ranked_orders
    }
    rating_count = 0
    binary_agreement_count = 0
    score_absolute_errors = []
    score_exact_matches = []
    score_within_one_matches = []
    score_brier_values = []
    human_level_counts = {str(level): 0 for level in range(_SCORE_LEVEL_COUNT)}
    predicted_level_counts = {
        str(level): 0 for level in range(_SCORE_LEVEL_COUNT)
    }

    for record_index, record in enumerate(records):
        labels = labels_by_query[record["query_id"]]
        gains = {}
        for candidate_id, judgment in labels.items():
            score = judgment["reusability_score"]
            gains[candidate_id] = float(2**score - 1)
            human_level_counts[str(score)] += 1
            rating_count += 1
            binary_agreement_count += int(
                (score >= 3)
                == (
                    record["judgments"][candidate_id]["relevant"]
                    and record["judgments"][candidate_id]["translation_faithful"]
                )
            )
        for method, orders in ranked_orders.items():
            for cutoff in cutoffs:
                ndcg_sums[method][cutoff] += _graded_ndcg(
                    orders[record_index],
                    gains,
                    cutoff,
                )

        score_values = record["score_values"]
        if score_values is None:
            continue
        for candidate_id, value in score_values.items():
            human_score = labels[candidate_id]["reusability_score"]
            probabilities = value["probabilities"]
            predicted_level = max(
                range(_SCORE_LEVEL_COUNT),
                key=lambda level: probabilities[level],
            )
            predicted_level_counts[str(predicted_level)] += 1
            score_absolute_errors.append(abs(value["score"] - human_score))
            score_exact_matches.append(predicted_level == human_score)
            score_within_one_matches.append(abs(predicted_level - human_score) <= 1)
            score_brier_values.append(
                math.fsum(
                    (probabilities[level] - float(level == human_score)) ** 2
                    for level in range(_SCORE_LEVEL_COUNT)
                )
            )

    query_count = len(records)
    return {
        "candidate_label_count": rating_count,
        "binary_usable_threshold_3_agreement_rate": _ratio(
            binary_agreement_count,
            rating_count,
        ),
        "binary_usable_threshold_3_agreement_count": binary_agreement_count,
        "human_score_histogram": human_level_counts,
        "ranking": {
            method: {
                f"ndcg_at_{cutoff}": round(
                    ndcg_sums[method][cutoff] / query_count,
                    6,
                )
                for cutoff in cutoffs
            }
            for method in ranked_orders
        },
        "score_calibration": {
            "observation_count": len(score_absolute_errors),
            "expected_score_mean_absolute_error": (
                round(
                    math.fsum(score_absolute_errors)
                    / len(score_absolute_errors),
                    6,
                )
                if score_absolute_errors
                else None
            ),
            "most_probable_level_accuracy": (
                round(
                    sum(score_exact_matches) / len(score_exact_matches),
                    6,
                )
                if score_exact_matches
                else None
            ),
            "most_probable_level_within_one_accuracy": (
                round(
                    sum(score_within_one_matches) / len(score_within_one_matches),
                    6,
                )
                if score_within_one_matches
                else None
            ),
            "multiclass_brier_score": (
                round(
                    math.fsum(score_brier_values) / len(score_brier_values),
                    6,
                )
                if score_brier_values
                else None
            ),
            "most_probable_level_histogram": predicted_level_counts,
        },
    }


def _graded_ndcg(order, gains, cutoff):
    ideal = sorted(gains.values(), reverse=True)[:cutoff]
    ideal_dcg = math.fsum(
        gain / math.log2(rank + 2)
        for rank, gain in enumerate(ideal)
    )
    if ideal_dcg == 0:
        return 1.0
    actual_dcg = math.fsum(
        gains[candidate_id] / math.log2(rank + 2)
        for rank, candidate_id in enumerate(order[:cutoff])
    )
    return actual_dcg / ideal_dcg


def _ranking_hits(record, order, accepts):
    judgments = record["judgments"]
    hits = {}
    first_rank = next(
        (
            index
            for index, candidate_id in enumerate(order, start=1)
            if accepts(judgments[candidate_id])
        ),
        None,
    )
    for cutoff in _RANK_CUTOFFS:
        hits[cutoff] = {
            "hit": first_rank is not None and first_rank <= cutoff,
            "reciprocal_rank": (
                1 / first_rank
                if first_rank is not None and first_rank <= cutoff
                else 0.0
            ),
        }
    return {
        "top1": bool(order and accepts(judgments[order[0]])),
        "cutoffs": hits,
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


def _require_fields(value, expected, label):
    if not isinstance(value, dict) or set(value) != expected:
        raise ValueError(f"{label} has invalid fields.")


def _validate_decision_scores(value, candidate_ids, label):
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != set(candidate_ids):
        raise ValueError(f"{label} must match candidate IDs exactly.")
    normalized = {}
    for candidate_id, scores in value.items():
        _require_fields(scores, _SCORE_FIELDS, f"{label} item")
        normalized_scores = {
            field: _finite_probability(scores[field], f"{label} {field}")
            for field in _SCORE_FIELDS
        }
        if not (
            is_valid_noul_yes_probability(
                normalized_scores["relevance_yes_probability"]
            )
            and is_valid_noul_yes_probability(
                normalized_scores["translation_faithful_yes_probability"]
            )
        ):
            raise ValueError(
                f"{label} Noul probabilities must be between 0.01 and 0.99."
            )
        if not (
            noul_confidence_matches_probability(
                normalized_scores["relevance_yes_probability"],
                normalized_scores["relevance_confidence"],
            )
            and noul_confidence_matches_probability(
                normalized_scores["translation_faithful_yes_probability"],
                normalized_scores["translation_faithful_confidence"],
            )
        ):
            raise ValueError(
                f"{label} Noul confidence does not match its probabilities."
            )
        normalized[candidate_id] = normalized_scores
    return normalized


def _validate_choice_probabilities(value, candidate_ids, label):
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != set(candidate_ids):
        raise ValueError(f"{label} must match candidate IDs exactly.")
    return {
        candidate_id: _finite_probability(
            value[candidate_id],
            f"{label} {candidate_id}",
        )
        for candidate_id in candidate_ids
    }


def _validate_score_values(value, candidate_ids, label):
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != set(candidate_ids):
        raise ValueError(f"{label} must match candidate IDs exactly.")
    normalized = {}
    for candidate_id, item in value.items():
        _require_fields(
            item,
            {"score", "probabilities", "confidence"},
            f"{label} item",
        )
        score = _finite_non_negative(item["score"], f"{label} score")
        if score > _SCORE_LEVEL_COUNT - 1:
            raise ValueError(f"{label} score must be between 0 and 4.")
        probabilities = item["probabilities"]
        if (
            not isinstance(probabilities, list)
            or len(probabilities) != _SCORE_LEVEL_COUNT
        ):
            raise ValueError(f"{label} probabilities must contain five levels.")
        probabilities = [
            _finite_probability(probability, f"{label} probability")
            for probability in probabilities
        ]
        if abs(math.fsum(probabilities) - 1.0) > 0.01:
            raise ValueError(f"{label} probabilities must sum to one.")
        expected_score = math.fsum(
            level * probability
            for level, probability in enumerate(probabilities)
        )
        if abs(score - expected_score) > 0.01:
            raise ValueError(f"{label} weighted score is inconsistent.")
        confidence = _finite_probability(
            item["confidence"],
            f"{label} confidence",
        )
        normalized[candidate_id] = {
            "score": score,
            "probabilities": probabilities,
            "confidence": confidence,
        }
    return normalized


def _score_order_for_policy(cosine_order, score_values):
    return sorted(
        cosine_order,
        key=lambda candidate_id: (
            -score_values[candidate_id]["score"],
            cosine_order.index(candidate_id),
        ),
    )


def _choice_order_for_policy(
    cosine_order,
    decision_scores,
    choice_probabilities,
    none_probability,
    confidence,
    minimum_useful_score,
    minimum_score_margin,
):
    option_probabilities = {
        candidate_id: choice_probabilities[candidate_id]
        for candidate_id in cosine_order
    }
    option_probabilities["none_usable"] = none_probability
    if abs(math.fsum(option_probabilities.values()) - 1.0) > 0.01:
        raise ValueError("Choice probabilities must sum to one.")
    selected_option = max(option_probabilities, key=option_probabilities.get)
    competing_probability = max(
        probability
        for option_id, probability in option_probabilities.items()
        if option_id != selected_option
    )
    selected_probability = option_probabilities[selected_option]
    if (
        selected_probability < minimum_useful_score
        or confidence < minimum_useful_score
        or abs(confidence - selected_probability) > 0.01
        or selected_probability - competing_probability < minimum_score_margin
    ):
        return None, "uncertain"
    if selected_option == "none_usable":
        return [], "no_usable_candidate"
    selected_score = (
        decision_scores.get(selected_option)
        if decision_scores is not None
        else None
    )
    if (
        selected_score is None
        or min(selected_score.values()) < minimum_useful_score
    ):
        return None, "uncertain"
    if selected_option == cosine_order[0]:
        return None, "unchanged"
    return [
        selected_option,
        *[
            candidate_id
            for candidate_id in cosine_order
            if candidate_id != selected_option
        ],
    ], "promoted"


def _decision_order_for_policy(
    cosine_order,
    decision_scores,
    minimum_useful_score,
    minimum_score_margin,
):
    if decision_scores is None:
        return None, "uncertain"
    candidate_scores = {
        candidate_id: min(scores.values())
        for candidate_id, scores in decision_scores.items()
    }
    ranked_ids = sorted(
        cosine_order,
        key=lambda candidate_id: (
            candidate_scores[candidate_id],
            cosine_order.index(candidate_id),
        ),
        reverse=True,
    )
    best_candidate = ranked_ids[0]
    best_score = candidate_scores[best_candidate]
    second_score = candidate_scores[ranked_ids[1]]
    if (
        best_score < minimum_useful_score
        or best_score - second_score < minimum_score_margin
    ):
        return None, "uncertain"
    if best_candidate == cosine_order[0]:
        return None, "unchanged"
    return [
        best_candidate,
        *[candidate_id for candidate_id in cosine_order if candidate_id != best_candidate],
    ], "promoted"


def _identifier(value, label):
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise ValueError(f"{label} must be a short non-text identifier.")
    return value


def _ranking(value, candidate_ids, label):
    if not isinstance(value, list):
        raise ValueError(f"{label} must be an ordered list of candidate IDs.")
    ranking = [
        _identifier(item, f"{label} candidate ID")
        for item in value
    ]
    if len(ranking) != len(candidate_ids) or set(ranking) != set(candidate_ids):
        raise ValueError(f"{label} must rank every candidate exactly once.")
    return ranking


def _finite_non_negative(value, label):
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


def _finite_probability(value, label):
    normalized = _finite_non_negative(value, label)
    if normalized > 1:
        raise ValueError(f"{label} must be between 0 and 1.")
    return normalized


def _ratio(numerator, denominator):
    if denominator == 0:
        return None
    return round(numerator / denominator, 6)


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
