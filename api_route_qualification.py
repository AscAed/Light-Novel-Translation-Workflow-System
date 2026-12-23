"""Strict loading for unsigned, route-bound API L2 qualification receipts."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
from urllib.parse import urlsplit

from api_l2_taxonomy import FINDING_TARGETS, TAXONOMY_SHA256
from utils import open_regular_file


ROUTE_QUALIFICATION_RECEIPT_SCHEMA = (
    "translatorai.api-route-qualification-receipt.v3"
)
ROUTE_QUALIFICATION_REPORT_SCHEMA = (
    "translatorai.api-l2-route-qualification-report.v3"
)
HELD_OUT_EVALUATION_SCHEMA = "translatorai.api-l2-held-out-evaluation.v3"
_MAX_RECEIPT_BYTES = 64 * 1024
_MAX_REPORT_BYTES = 64 * 1024
_MAX_QUALIFICATION_TRIALS = 100_000
_HEX_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_CATEGORIES = frozenset(
    {"source_text", "translation_text", "book_knowledge"}
)
_RECEIPT_FIELDS = frozenset(
    {
        "schema",
        "status",
        "qualified_at_utc",
        "expires_at_utc",
        "policy_sha256",
        "route",
        "qualification",
    }
)
_ROUTE_FIELDS = frozenset(
    {
        "provider_id",
        "endpoint",
        "protocol",
        "model",
        "profile_sha256",
        "grant_categories",
    }
)
_QUALIFICATION_FIELDS = frozenset(
    {
        "report_schema",
        "report_sha256",
        "taxonomy_sha256",
        "evaluation_config_sha256",
        "independence_audit_sha256",
        "held_out_results_sha256",
    }
)
_HELD_OUT_EVALUATION_FIELDS = frozenset(
    {
        "schema",
        "split",
        "route",
        "policy_sha256",
        "taxonomy_sha256",
        "evaluation_config_sha256",
        "held_out_packet_sha256",
        "held_out_key_sha256",
        "independence_audit_sha256",
        "held_out_results_sha256",
        "case_count",
        "missing_result_count",
        "abstained_result_count",
        "mapped_verdict_mismatch_count",
        "severity_counts",
        "finding_code_counts",
        "clean_case_count",
        "clean_case_reviewed_count",
        "clean_case_false_positive_count",
    }
)
_QUALIFICATION_REPORT_FIELDS = frozenset(
    {
        "schema",
        "split",
        "status",
        "qualification_claim_allowed",
        "route",
        "policy_sha256",
        "taxonomy_sha256",
        "evaluation_config_sha256",
        "held_out_packet_sha256",
        "held_out_key_sha256",
        "independence_audit_sha256",
        "held_out_results_sha256",
        "case_count",
        "missing_result_count",
        "abstained_result_count",
        "mapped_verdict_mismatch_count",
        "severity_counts",
        "finding_code_counts",
        "finding_code_recall",
        "clean_case_count",
        "clean_case_reviewed_count",
        "clean_case_false_positive_count",
        "confidence_bounds",
    }
)
_SEVERITY_LEVELS = ("severe", "major", "minor")
_SEVERITY_THRESHOLDS = {
    "severe": 0.95,
    "major": 0.90,
    "minor": 0.70,
}
_CONFIDENCE_BOUNDS = frozenset(
    {
        "severe_recall_lower_95",
        "major_recall_lower_95",
        "minor_recall_lower_95",
        "clean_false_positive_upper_95",
    }
)


class RouteQualificationReceiptError(PermissionError):
    """A route qualification receipt is absent, stale, or inconsistent."""


class RouteQualificationReportError(PermissionError):
    """A route qualification report is absent, stale, or inconsistent."""


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_json_constant(_value):
    raise ValueError("non-finite JSON number")


def _read_receipt(path: str | Path) -> dict:
    try:
        with open_regular_file(str(Path(path)), binary=True) as stream:
            raw = stream.read(_MAX_RECEIPT_BYTES + 1)
    except (OSError, ValueError, TypeError):
        raise RouteQualificationReceiptError(
            "Route qualification receipt is unavailable."
        ) from None
    if len(raw) > _MAX_RECEIPT_BYTES:
        raise RouteQualificationReceiptError(
            "Route qualification receipt exceeds the size limit."
        )
    try:
        receipt = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
    except (UnicodeDecodeError, ValueError, json.JSONDecodeError):
        raise RouteQualificationReceiptError(
            "Route qualification receipt is invalid JSON."
        ) from None
    if not isinstance(receipt, dict):
        raise RouteQualificationReceiptError(
            "Route qualification receipt must be an object."
        )
    return receipt


def _utc_timestamp(value, field_name: str) -> datetime:
    if not isinstance(value, str) or not value or len(value) > 64:
        raise RouteQualificationReceiptError(
            f"Route qualification receipt {field_name} is invalid."
        )
    try:
        parsed = datetime.fromisoformat(
            value[:-1] + "+00:00" if value.endswith("Z") else value
        )
    except ValueError:
        raise RouteQualificationReceiptError(
            f"Route qualification receipt {field_name} is invalid."
        ) from None
    if (
        parsed.tzinfo is None
        or parsed.utcoffset() is None
        or parsed.utcoffset() != timedelta(0)
    ):
        raise RouteQualificationReceiptError(
            f"Route qualification receipt {field_name} must use UTC."
        )
    return parsed.astimezone(timezone.utc)


def _validate_route(route) -> dict:
    if not isinstance(route, dict) or set(route) != _ROUTE_FIELDS:
        raise RouteQualificationReceiptError(
            "Route qualification receipt route fields are invalid."
        )
    for field_name in ("provider_id", "protocol", "model"):
        value = route[field_name]
        if not isinstance(value, str) or not value or len(value) > 256:
            raise RouteQualificationReceiptError(
                "Route qualification receipt route is invalid."
            )
    endpoint = route["endpoint"]
    try:
        parsed = urlsplit(endpoint) if isinstance(endpoint, str) else None
        valid_endpoint = (
            parsed is not None
            and parsed.scheme in {"http", "https"}
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
            and not parsed.query
            and not parsed.fragment
        )
    except ValueError:
        valid_endpoint = False
    if not valid_endpoint:
        raise RouteQualificationReceiptError(
            "Route qualification receipt endpoint is invalid."
        )
    profile_digest = route["profile_sha256"]
    if (
        not isinstance(profile_digest, str)
        or not _HEX_SHA256.fullmatch(profile_digest)
    ):
        raise RouteQualificationReceiptError(
            "Route qualification receipt profile digest is invalid."
        )
    categories = route["grant_categories"]
    if (
        not isinstance(categories, list)
        or not categories
        or any(not isinstance(category, str) for category in categories)
        or categories != sorted(set(categories))
        or not set(categories) <= _CATEGORIES
    ):
        raise RouteQualificationReceiptError(
            "Route qualification receipt grants are invalid."
        )
    return route


def _validate_qualification(qualification) -> None:
    if (
        not isinstance(qualification, dict)
        or set(qualification) != _QUALIFICATION_FIELDS
        or qualification["report_schema"] != ROUTE_QUALIFICATION_REPORT_SCHEMA
    ):
        raise RouteQualificationReceiptError(
            "Route qualification evidence fields are invalid."
        )
    for field_name in _QUALIFICATION_FIELDS - {"report_schema"}:
        value = qualification[field_name]
        if not isinstance(value, str) or not _HEX_SHA256.fullmatch(value):
            raise RouteQualificationReceiptError(
                "Route qualification evidence digest is invalid."
            )


def _valid_sha256(value) -> bool:
    return isinstance(value, str) and _HEX_SHA256.fullmatch(value) is not None


def _expected_route_record(expected_route) -> dict:
    if (
        not isinstance(expected_route, dict)
        or set(expected_route) != _ROUTE_FIELDS
    ):
        raise RouteQualificationReportError(
            "Expected route binding is invalid."
        )
    normalized = dict(expected_route)
    categories = normalized.get("grant_categories")
    if (
        not isinstance(categories, (tuple, list))
        or any(not isinstance(category, str) for category in categories)
    ):
        raise RouteQualificationReportError(
            "Expected route binding is invalid."
        )
    normalized["grant_categories"] = sorted(set(categories))
    try:
        return _validate_route(normalized)
    except RouteQualificationReceiptError as exc:
        raise RouteQualificationReportError(
            "Expected route binding is invalid."
        ) from exc


def _count(value, field_name: str, *, minimum: int = 0) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < minimum
        or value > _MAX_QUALIFICATION_TRIALS
    ):
        raise RouteQualificationReportError(
            f"Route qualification report {field_name} is invalid."
        )
    return value


def _binomial_log_probability(trials: int, successes: int, probability: float):
    return (
        math.lgamma(trials + 1)
        - math.lgamma(successes + 1)
        - math.lgamma(trials - successes + 1)
        + successes * math.log(probability)
        + (trials - successes) * math.log1p(-probability)
    )


def _binomial_upper_tail(trials: int, successes: int, probability: float) -> float:
    if successes == 0:
        return 1.0
    if probability <= 0.0:
        return 0.0
    if probability >= 1.0:
        return 1.0
    term = math.exp(
        _binomial_log_probability(trials, successes, probability)
    )
    total = term
    odds = probability / (1.0 - probability)
    for outcome in range(successes, trials):
        term *= (trials - outcome) / (outcome + 1) * odds
        total += term
    return min(total, 1.0)


def _binomial_lower_tail(trials: int, successes: int, probability: float) -> float:
    if successes == trials:
        return 1.0
    if probability <= 0.0:
        return 1.0
    if probability >= 1.0:
        return 0.0
    term = math.exp(
        _binomial_log_probability(trials, successes, probability)
    )
    total = term
    odds = (1.0 - probability) / probability
    for outcome in range(successes, 0, -1):
        term *= outcome / (trials - outcome + 1) * odds
        total += term
    return min(total, 1.0)


def _one_sided_exact_lower_bound(
    successes: int,
    trials: int,
    *,
    alpha: float = 0.05,
) -> float:
    if successes == 0:
        return 0.0
    if successes == trials:
        return alpha ** (1.0 / trials)
    low, high = 0.0, 1.0
    for _ in range(64):
        midpoint = (low + high) / 2.0
        if _binomial_upper_tail(trials, successes, midpoint) >= alpha:
            high = midpoint
        else:
            low = midpoint
    return (low + high) / 2.0


def _one_sided_exact_upper_bound(
    successes: int,
    trials: int,
    *,
    alpha: float = 0.05,
) -> float:
    if successes == trials:
        return 1.0
    if successes == 0:
        return 1.0 - alpha ** (1.0 / trials)
    low, high = 0.0, 1.0
    for _ in range(64):
        midpoint = (low + high) / 2.0
        if _binomial_lower_tail(trials, successes, midpoint) > alpha:
            low = midpoint
        else:
            high = midpoint
    return (low + high) / 2.0


def _validate_held_out_evaluation(evaluation) -> dict:
    if (
        not isinstance(evaluation, dict)
        or set(evaluation) != _HELD_OUT_EVALUATION_FIELDS
        or evaluation.get("schema") != HELD_OUT_EVALUATION_SCHEMA
        or evaluation.get("split") != "held_out"
    ):
        raise RouteQualificationReportError(
            "Only a versioned held-out evaluation is supported."
        )
    normalized = dict(evaluation)
    try:
        normalized["route"] = _validate_route(evaluation["route"])
    except RouteQualificationReceiptError as exc:
        raise RouteQualificationReportError(
            "Route qualification evaluation route is invalid."
        ) from exc
    for field_name in (
        "policy_sha256",
        "taxonomy_sha256",
        "evaluation_config_sha256",
        "held_out_packet_sha256",
        "held_out_key_sha256",
        "independence_audit_sha256",
        "held_out_results_sha256",
    ):
        if not _valid_sha256(evaluation[field_name]):
            raise RouteQualificationReportError(
                f"Route qualification evaluation {field_name} is invalid."
            )
    if (
        evaluation["taxonomy_sha256"] != TAXONOMY_SHA256
        or evaluation["case_count"] == 0
    ):
        raise RouteQualificationReportError(
            "Route qualification evaluation taxonomy or case count is invalid."
        )
    for field_name in (
        "case_count",
        "missing_result_count",
        "abstained_result_count",
        "mapped_verdict_mismatch_count",
        "clean_case_count",
        "clean_case_reviewed_count",
        "clean_case_false_positive_count",
    ):
        normalized[field_name] = _count(
            evaluation[field_name],
            field_name,
            minimum=1 if field_name == "case_count" else 0,
        )
    if (
        normalized["missing_result_count"] > normalized["case_count"]
        or normalized["abstained_result_count"] > normalized["case_count"]
        or normalized["clean_case_count"] > normalized["case_count"]
        or normalized["clean_case_reviewed_count"]
        > normalized["clean_case_count"]
        or normalized["clean_case_false_positive_count"]
        > normalized["clean_case_reviewed_count"]
    ):
        raise RouteQualificationReportError(
            "Route qualification evaluation counts are inconsistent."
        )
    severity_counts = evaluation["severity_counts"]
    if (
        not isinstance(severity_counts, dict)
        or set(severity_counts) != set(_SEVERITY_LEVELS)
    ):
        raise RouteQualificationReportError(
            "Route qualification severity counts are invalid."
        )
    normalized_severity_counts = {}
    for severity in _SEVERITY_LEVELS:
        counts = severity_counts[severity]
        if (
            not isinstance(counts, dict)
            or set(counts) != {"detected_units", "eligible_units"}
        ):
            raise RouteQualificationReportError(
                "Route qualification severity counts are invalid."
            )
        detected = _count(counts["detected_units"], "detected_units")
        eligible = _count(
            counts["eligible_units"],
            "eligible_units",
            minimum=1,
        )
        if detected > eligible:
            raise RouteQualificationReportError(
                "Route qualification severity counts are inconsistent."
            )
        normalized_severity_counts[severity] = {
            "detected_units": detected,
            "eligible_units": eligible,
        }
    positive_case_count = (
        normalized["case_count"] - normalized["clean_case_count"]
    )
    if (
        normalized["mapped_verdict_mismatch_count"]
        > normalized["case_count"]
        or any(
            counts["eligible_units"] > positive_case_count
            for counts in normalized_severity_counts.values()
        )
    ):
        raise RouteQualificationReportError(
            "Route qualification evaluation counts are inconsistent."
        )
    normalized["severity_counts"] = normalized_severity_counts
    finding_code_counts = evaluation["finding_code_counts"]
    if (
        not isinstance(finding_code_counts, dict)
        or set(finding_code_counts) != set(FINDING_TARGETS)
    ):
        raise RouteQualificationReportError(
            "Route qualification finding-code coverage is invalid."
        )
    normalized_finding_code_counts = {}
    for code in sorted(FINDING_TARGETS):
        counts = finding_code_counts[code]
        if (
            not isinstance(counts, dict)
            or set(counts) != {"detected_units", "eligible_units"}
        ):
            raise RouteQualificationReportError(
                "Route qualification finding-code counts are invalid."
            )
        detected = _count(counts["detected_units"], "detected_units")
        eligible = _count(
            counts["eligible_units"],
            "eligible_units",
            minimum=1,
        )
        if detected > eligible or eligible > positive_case_count:
            raise RouteQualificationReportError(
                "Route qualification finding-code counts are inconsistent."
            )
        normalized_finding_code_counts[code] = {
            "detected_units": detected,
            "eligible_units": eligible,
        }
    normalized["finding_code_counts"] = normalized_finding_code_counts
    return normalized


def _qualification_confidence_bounds(evaluation) -> dict:
    bounds = {
        f"{severity}_recall_lower_95": _one_sided_exact_lower_bound(
            evaluation["severity_counts"][severity]["detected_units"],
            evaluation["severity_counts"][severity]["eligible_units"],
        )
        for severity in _SEVERITY_LEVELS
    }
    bounds["clean_false_positive_upper_95"] = (
        _one_sided_exact_upper_bound(
            evaluation["clean_case_false_positive_count"],
            evaluation["clean_case_reviewed_count"],
        )
        if evaluation["clean_case_reviewed_count"]
        else 1.0
    )
    return bounds


def _qualification_passes(evaluation, confidence_bounds) -> bool:
    return (
        evaluation["missing_result_count"] == 0
        and evaluation["abstained_result_count"] == 0
        and evaluation["mapped_verdict_mismatch_count"] == 0
        and evaluation["clean_case_reviewed_count"]
        == evaluation["clean_case_count"]
        and all(
            confidence_bounds[f"{severity}_recall_lower_95"]
            >= _SEVERITY_THRESHOLDS[severity]
            for severity in _SEVERITY_LEVELS
        )
        and confidence_bounds["clean_false_positive_upper_95"] <= 0.05
    )


def build_route_qualification_report(evaluation) -> dict:
    """Build a route-bound report from versioned, offline held-out counts."""
    normalized = _validate_held_out_evaluation(evaluation)
    confidence_bounds = _qualification_confidence_bounds(normalized)
    qualified = _qualification_passes(normalized, confidence_bounds)
    return {
        "schema": ROUTE_QUALIFICATION_REPORT_SCHEMA,
        "split": "held_out",
        "status": "qualified" if qualified else "not_qualified",
        "qualification_claim_allowed": qualified,
        "route": normalized["route"],
        "policy_sha256": normalized["policy_sha256"],
        "taxonomy_sha256": normalized["taxonomy_sha256"],
        "evaluation_config_sha256": normalized[
            "evaluation_config_sha256"
        ],
        "held_out_packet_sha256": normalized["held_out_packet_sha256"],
        "held_out_key_sha256": normalized["held_out_key_sha256"],
        "independence_audit_sha256": normalized[
            "independence_audit_sha256"
        ],
        "held_out_results_sha256": normalized["held_out_results_sha256"],
        "case_count": normalized["case_count"],
        "missing_result_count": normalized["missing_result_count"],
        "abstained_result_count": normalized["abstained_result_count"],
        "mapped_verdict_mismatch_count": normalized[
            "mapped_verdict_mismatch_count"
        ],
        "severity_counts": normalized["severity_counts"],
        "finding_code_counts": normalized["finding_code_counts"],
        "finding_code_recall": {
            code: counts["detected_units"] / counts["eligible_units"]
            for code, counts in normalized["finding_code_counts"].items()
        },
        "clean_case_count": normalized["clean_case_count"],
        "clean_case_reviewed_count": normalized[
            "clean_case_reviewed_count"
        ],
        "clean_case_false_positive_count": normalized[
            "clean_case_false_positive_count"
        ],
        "confidence_bounds": confidence_bounds,
    }


def validate_route_qualification_report(
    report,
    *,
    expected_route: dict,
    expected_policy_sha256: str,
    expected_evaluation_config_sha256: str,
    expected_independence_audit_sha256: str,
    expected_held_out_results_sha256: str,
    expected_taxonomy_sha256: str = TAXONOMY_SHA256,
) -> dict:
    """Strictly revalidate report contents and all active route/evidence bindings."""
    if (
        not isinstance(report, dict)
        or set(report) != _QUALIFICATION_REPORT_FIELDS
        or report.get("schema") != ROUTE_QUALIFICATION_REPORT_SCHEMA
        or report.get("split") != "held_out"
        or not isinstance(report.get("qualification_claim_allowed"), bool)
    ):
        raise RouteQualificationReportError(
            "Route qualification report fields or schema are invalid."
        )
    evaluation = {
        "schema": HELD_OUT_EVALUATION_SCHEMA,
        "split": "held_out",
        **{
            field_name: report[field_name]
            for field_name in _HELD_OUT_EVALUATION_FIELDS
            if field_name not in {"schema", "split"}
        },
    }
    rebuilt = build_route_qualification_report(evaluation)
    if report != rebuilt:
        raise RouteQualificationReportError(
            "Route qualification report contents are inconsistent."
        )
    expected_route_record = _expected_route_record(expected_route)
    if (
        report["status"] != "qualified"
        or not report["qualification_claim_allowed"]
        or report["route"] != expected_route_record
        or report["policy_sha256"] != expected_policy_sha256
        or report["taxonomy_sha256"] != expected_taxonomy_sha256
        or report["evaluation_config_sha256"]
        != expected_evaluation_config_sha256
        or report["independence_audit_sha256"]
        != expected_independence_audit_sha256
        or report["held_out_results_sha256"]
        != expected_held_out_results_sha256
        or not _valid_sha256(expected_policy_sha256)
        or not _valid_sha256(expected_taxonomy_sha256)
        or not _valid_sha256(expected_evaluation_config_sha256)
        or not _valid_sha256(expected_independence_audit_sha256)
        or not _valid_sha256(expected_held_out_results_sha256)
    ):
        raise RouteQualificationReportError(
            "Route qualification report is not valid for the active binding."
        )
    return rebuilt


def load_route_qualification_report(
    path: str | Path,
    *,
    expected_route: dict,
    expected_policy_sha256: str,
    expected_evaluation_config_sha256: str,
    expected_independence_audit_sha256: str,
    expected_held_out_results_sha256: str,
    expected_taxonomy_sha256: str = TAXONOMY_SHA256,
) -> dict:
    """Read strict JSON and revalidate its current route and evidence bindings."""
    try:
        with open_regular_file(str(Path(path)), binary=True) as stream:
            raw = stream.read(_MAX_REPORT_BYTES + 1)
    except (OSError, ValueError, TypeError):
        raise RouteQualificationReportError(
            "Route qualification report is unavailable."
        ) from None
    if len(raw) > _MAX_REPORT_BYTES:
        raise RouteQualificationReportError(
            "Route qualification report exceeds the size limit."
        )
    try:
        report = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
    except (UnicodeDecodeError, ValueError, json.JSONDecodeError):
        raise RouteQualificationReportError(
            "Route qualification report is invalid JSON."
        ) from None
    if not isinstance(report, dict):
        raise RouteQualificationReportError(
            "Route qualification report must be an object."
        )
    return validate_route_qualification_report(
        report,
        expected_route=expected_route,
        expected_policy_sha256=expected_policy_sha256,
        expected_evaluation_config_sha256=expected_evaluation_config_sha256,
        expected_independence_audit_sha256=expected_independence_audit_sha256,
        expected_held_out_results_sha256=expected_held_out_results_sha256,
        expected_taxonomy_sha256=expected_taxonomy_sha256,
    )


def load_route_qualification_receipt(
    path: str | Path,
    *,
    expected_route: dict,
    expected_policy_sha256: str,
    now: datetime | None = None,
) -> dict:
    """Load a v3 receipt and require exact match with the active route policy."""
    receipt = _read_receipt(path)
    if set(receipt) != _RECEIPT_FIELDS:
        raise RouteQualificationReceiptError(
            "Route qualification receipt fields are invalid."
        )
    if (
        receipt["schema"] != ROUTE_QUALIFICATION_RECEIPT_SCHEMA
        or receipt["status"] != "qualified"
    ):
        raise RouteQualificationReceiptError(
            "Route qualification receipt is not a supported qualification."
        )

    policy_digest = receipt["policy_sha256"]
    if (
        not isinstance(policy_digest, str)
        or not _HEX_SHA256.fullmatch(policy_digest)
        or policy_digest != expected_policy_sha256
        or not isinstance(expected_policy_sha256, str)
        or not _HEX_SHA256.fullmatch(expected_policy_sha256)
    ):
        raise RouteQualificationReceiptError(
            "Route qualification receipt policy does not match."
        )

    route = _validate_route(receipt["route"])
    try:
        expected_route_record = _expected_route_record(expected_route)
    except RouteQualificationReportError as exc:
        raise RouteQualificationReceiptError(
            "Expected route binding is invalid."
        ) from exc
    if route != expected_route_record:
        raise RouteQualificationReceiptError(
            "Route qualification receipt does not match the active route."
        )
    _validate_qualification(receipt["qualification"])

    qualified_at = _utc_timestamp(
        receipt["qualified_at_utc"],
        "qualified_at_utc",
    )
    expires_at = _utc_timestamp(
        receipt["expires_at_utc"],
        "expires_at_utc",
    )
    checked_at = now or datetime.now(timezone.utc)
    if (
        not isinstance(checked_at, datetime)
        or checked_at.tzinfo is None
        or checked_at.utcoffset() is None
    ):
        raise RouteQualificationReceiptError(
            "Receipt validation time must include a timezone."
        )
    checked_at = checked_at.astimezone(timezone.utc)
    if qualified_at > checked_at or expires_at <= checked_at:
        raise RouteQualificationReceiptError(
            "Route qualification receipt is not currently valid."
        )
    if expires_at <= qualified_at:
        raise RouteQualificationReceiptError(
            "Route qualification receipt expiry is invalid."
        )
    return receipt
