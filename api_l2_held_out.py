"""Strict, one-shot scoring contracts for API L2 held-out evaluations."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import unicodedata

from api_l2_evaluation import (
    OPTIMIZATION_POTENTIALS,
    SEVERITIES,
    VERDICTS,
    ApiL2EvaluationError,
    _CASE_ID,
    _REVIEW_CHECKS,
    _index_cases,
    _load_json_bytes,
    _read_file,
    _validate_anchor,
    _validate_mapped_failure_verdicts,
    _valid_text_object,
)
from api_l2_taxonomy import (
    FINDING_TARGETS,
    SEVERITY_GUIDANCE,
    TAXONOMY_ID,
    TAXONOMY_SHA256,
)
from api_route_qualification import (
    HELD_OUT_EVALUATION_SCHEMA,
    RouteQualificationReportError,
    RouteQualificationReceiptError,
    _SEVERITY_THRESHOLDS,
    _validate_held_out_evaluation,
    _validate_route,
)
from translation_review_state import REVIEW_STAGES


EVALUATION_CONFIG_SCHEMA = "translatorai.api-l2-evaluation-config.v3"
HELD_OUT_PACKET_SCHEMA = "translatorai.api-l2-held-out-packet.v3"
HELD_OUT_PACKET_V2_SCHEMA = "translatorai.api-l2-held-out-packet.v2"
HELD_OUT_GENERATION_MANIFEST_SCHEMA = (
    "translatorai.api-l2-held-out-generation-manifest.v2"
)
HELD_OUT_GENERATION_MANIFEST_V1_SCHEMA = (
    "translatorai.api-l2-held-out-generation-manifest.v1"
)
HELD_OUT_KEY_SCHEMA = "translatorai.api-l2-held-out-key.v4"
HELD_OUT_INDEPENDENCE_AUDIT_SCHEMA = (
    "translatorai.api-l2-held-out-independence-audit.v2"
)
HELD_OUT_ADJUDICATION_REQUEST_SCHEMA = (
    "translatorai.api-l2-held-out-adjudication-request.v4"
)
HELD_OUT_ADJUDICATION_RESULT_SCHEMA = (
    "translatorai.api-l2-held-out-adjudication-result.v4"
)
HELD_OUT_REVIEW_REQUEST_SCHEMA = (
    "translatorai.api-l2-route-reviewer-request.v2"
)
HELD_OUT_REVIEW_RESULT_SCHEMA = (
    "translatorai.api-l2-route-reviewer-result.v2"
)
HELD_OUT_RESULTS_LOCK_SCHEMA = "translatorai.api-l2-results-lock.v1"
HELD_OUT_CONSUMPTION_SCHEMA = "translatorai.api-l2-consumption.v1"
HELD_OUT_UNIT_DEFINITION = "independent_story_premise_cluster_v1"
REVIEW_POLICY_ID = "translatorai.api-l2-review-policy.v1"

_MAX_ARTIFACT_BYTES = 2 * 1024 * 1024
_HEX_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_UNIT_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
_REVIEWER_TASK = (
    "Compare the Japanese source and Chinese candidate. Report only supported "
    "findings. Treat the supplied review context as version-bound evidence for "
    "story facts, glossary, voice guidance, and format rules; do not infer "
    "missing context. Do not quote text. Return one JSON object with schema exactly "
    "the reviewer_result_schema value in this request. Copy case_id and all "
    "digest fields, including case_sha256, request_sha256, "
    "evaluation_config_sha256, route_sha256, policy_sha256, taxonomy_id, "
    "taxonomy_sha256, status, stage_verdicts, publication_checks, "
    "optimization_potential, and findings. Copy all digests exactly. Include "
    "every declared stage and check with pass, fail, or inconclusive. Status "
    "is reviewed or abstain; abstain requires all verdicts inconclusive and "
    "no findings. Each finding has code, severity, and anchor. Use exactly "
    "one primary code per defect. Apply 信 > 达 > 雅: fluency or style cannot "
    "offset a fidelity error. Sensitive-content verdicts must remain "
    "inconclusive because this request does not include a content policy. For "
    "Japanese ruby markup <ruby>base<rt>reading</rt></ruby>, treat reading as "
    "pronunciation evidence. Report ruby loss only when it changes identity, "
    "meaning, wordplay, or a documented canonical name, or violates an "
    "explicit format rule; ordinary Chinese localization need not preserve "
    "Japanese ruby."
)
REVIEWER_PROMPT_SHA256 = hashlib.sha256(
    _REVIEWER_TASK.encode("utf-8")
).hexdigest()
REVIEW_POLICY_SHA256 = hashlib.sha256(
    json.dumps(
        {
            "policy_id": REVIEW_POLICY_ID,
            "reviewer_prompt_sha256": REVIEWER_PROMPT_SHA256,
            "taxonomy_sha256": TAXONOMY_SHA256,
            "review_stages": list(REVIEW_STAGES),
            "publication_checks": sorted(_REVIEW_CHECKS),
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
).hexdigest()

_PACKET_FIELDS = {
    "schema",
    "packet_id",
    "split",
    "unit_definition",
    "generation_manifest",
    "cases",
}
_GENERATION_MANIFEST_FIELDS = {
    "schema",
    "generator_route",
    "generator_route_sha256",
    "generator_prompt_sha256",
    "generator_config_sha256",
    "units",
}
_GENERATION_UNIT_FIELDS = {
    "unit_id",
    "premise",
    "generation_request_sha256",
    "case_ids",
    "generated_content_sha256",
}
_REVIEW_CONTEXT_FIELDS = {
    "story_facts",
    "glossary",
    "character_voice_guides",
    "narrative_style_guides",
    "format_rules",
}
_CONFIG_FIELDS = {
    "schema",
    "config_id",
    "route",
    "policy_sha256",
    "taxonomy_sha256",
    "reviewer_prompt_sha256",
    "parameters",
    "stages",
    "sample_plan",
    "qualification_rules",
}
_EVALUATION_STAGE_NAMES = (
    "generation",
    "independence_audit",
    "adjudication",
    "reviewer",
)
_EVALUATION_STAGE_FIELDS = {
    "route",
    "prompt_sha256",
    "request_schema",
    "result_schema",
    "parameters",
}
_EVALUATION_STAGE_CONTRACTS = {
    "generation": (
        "translatorai.api-l2-held-out-generation-request.v3",
        "translatorai.api-l2-held-out-generation-result.v2",
    ),
    "independence_audit": (
        "translatorai.api-l2-held-out-independence-audit-request.v2",
        "translatorai.api-l2-held-out-independence-audit-result.v2",
    ),
    "adjudication": (
        HELD_OUT_ADJUDICATION_REQUEST_SCHEMA,
        HELD_OUT_ADJUDICATION_RESULT_SCHEMA,
    ),
    "reviewer": (
        HELD_OUT_REVIEW_REQUEST_SCHEMA,
        HELD_OUT_REVIEW_RESULT_SCHEMA,
    ),
}
_SAMPLE_PLAN_FIELDS = {
    "unit_definition",
    "counting_rule",
    "min_independent_units",
    "min_independent_units_by_finding_code",
}
_QUALIFICATION_RULE_FIELDS = {
    "confidence_method",
    "severity_recall_lower_bounds",
    "clean_false_positive_upper_bound",
    "require_zero_missing_results",
    "require_zero_abstained_results",
    "require_zero_verdict_mismatches",
}
_KEY_FIELDS = {
    "schema",
    "key_id",
    "split",
    "notice",
    "taxonomy_id",
    "taxonomy_sha256",
    "packet_content_sha256",
    "adjudicator_prompt_sha256",
    "adjudicator_requests_sha256",
    "adjudicator_config_sha256",
    "adjudication_mode",
    "adjudicator_route",
    "adjudicator_route_sha256",
    "blind_to_reviewer_results",
    "independence_audit",
    "unit_adjudications",
    "cases",
}
_INDEPENDENCE_AUDIT_FIELDS = {
    "schema",
    "packet_content_sha256",
    "request_sha256",
    "audit_config_sha256",
    "audit_prompt_sha256",
    "audit_route",
    "audit_route_sha256",
    "unit_ids",
    "blind_to_reviewer_results",
    "independent",
    "basis",
    "duplicate_groups",
}
_KEY_CASE_FIELDS = {
    "id",
    "findings",
    "stage_verdicts",
    "publication_checks",
    "adjudication_note",
}
_REVIEW_RESULT_FIELDS = {
    "schema",
    "case_id",
    "case_sha256",
    "request_sha256",
    "evaluation_config_sha256",
    "route_sha256",
    "policy_sha256",
    "taxonomy_id",
    "taxonomy_sha256",
    "status",
    "stage_verdicts",
    "publication_checks",
    "optimization_potential",
    "findings",
}
_RESULTS_LOCK_FIELDS = {
    "schema",
    "packet_sha256",
    "evaluation_config_sha256",
    "route_sha256",
    "policy_sha256",
    "results_sha256",
    "result_count",
    "locked_at_utc",
}
_CONSUMPTION_FIELDS = {
    "schema",
    "packet_sha256",
    "evaluation_config_sha256",
    "route_sha256",
    "policy_sha256",
    "results_sha256",
    "claimed_at_utc",
}


class HeldOutEvaluationError(ValueError):
    """A held-out artifact or one-shot evaluation violates its contract."""


def canonical_sha256(value) -> str:
    try:
        encoded = json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise HeldOutEvaluationError(
            "Held-out artifact is not canonical JSON data."
        ) from exc
    if len(encoded) > _MAX_ARTIFACT_BYTES:
        raise HeldOutEvaluationError("Held-out artifact exceeds the size limit.")
    return hashlib.sha256(encoded).hexdigest()


def _normalized_story_premise(value):
    normalized = unicodedata.normalize("NFKC", value)
    return " ".join(normalized.split()).casefold()


def _read_json(path, label):
    try:
        raw = _read_file(path, label)
        return _load_json_bytes(raw, label)
    except (ApiL2EvaluationError, OSError, ValueError) as exc:
        raise HeldOutEvaluationError(f"{label} could not be loaded.") from exc


def _valid_digest(value) -> bool:
    return isinstance(value, str) and bool(_HEX_SHA256.fullmatch(value))


def _validate_l2_route(route, label):
    try:
        normalized = _validate_route(route)
    except (RouteQualificationReceiptError, KeyError, TypeError) as exc:
        raise HeldOutEvaluationError(f"{label} route binding is invalid.") from exc
    if not {"source_text", "translation_text"} <= set(
        normalized["grant_categories"]
    ):
        raise HeldOutEvaluationError(
            f"{label} route lacks source or translation grants."
        )
    return dict(normalized)


def _validate_evaluation_parameters(value, label):
    if not isinstance(value, dict):
        raise HeldOutEvaluationError(f"{label} parameters are invalid.")
    if set(value) - {"temperature", "top_p", "max_output_tokens"}:
        raise HeldOutEvaluationError(f"{label} parameters are invalid.")
    for name, minimum, maximum in (
        ("temperature", 0, 2),
        ("top_p", 0, 1),
    ):
        item = value.get(name)
        if item is not None and (
            isinstance(item, bool)
            or not isinstance(item, (int, float))
            or not math.isfinite(item)
            or not minimum <= item <= maximum
        ):
            raise HeldOutEvaluationError(f"{label} parameters are invalid.")
    output_tokens = value.get("max_output_tokens")
    if (
        isinstance(output_tokens, bool)
        or not isinstance(output_tokens, int)
        or not 1 <= output_tokens <= 32768
    ):
        raise HeldOutEvaluationError(f"{label} parameters are invalid.")
    return dict(value)


def _validate_frozen_stage(name, value):
    if (
        not isinstance(value, dict)
        or set(value) != _EVALUATION_STAGE_FIELDS
    ):
        raise HeldOutEvaluationError(
            f"Held-out evaluation {name} stage is invalid."
        )
    request_schema, result_schema = _EVALUATION_STAGE_CONTRACTS[name]
    if (
        not _valid_digest(value.get("prompt_sha256"))
        or value.get("request_schema") != request_schema
        or value.get("result_schema") != result_schema
    ):
        raise HeldOutEvaluationError(
            f"Held-out evaluation {name} stage contract is invalid."
        )
    route = _validate_l2_route(
        value["route"],
        f"Held-out evaluation {name}",
    )
    return {
        "route": route,
        "prompt_sha256": value["prompt_sha256"],
        "request_schema": request_schema,
        "result_schema": result_schema,
        "parameters": _validate_evaluation_parameters(
            value["parameters"],
            f"Held-out evaluation {name}",
        ),
    }


def _validate_sample_plan(value):
    if (
        not isinstance(value, dict)
        or set(value) != _SAMPLE_PLAN_FIELDS
        or value.get("unit_definition") != HELD_OUT_UNIT_DEFINITION
        or value.get("counting_rule")
        != "one_story_premise_cluster_per_unit"
    ):
        raise HeldOutEvaluationError(
            "Held-out evaluation sample plan is invalid."
        )
    counts = value.get("min_independent_units")
    code_counts = value.get("min_independent_units_by_finding_code")
    if (
        not isinstance(counts, dict)
        or set(counts) != {"severe", "major", "minor", "clean"}
        or any(
            isinstance(item, bool)
            or not isinstance(item, int)
            or item < 1
            for item in counts.values()
        )
    ):
        raise HeldOutEvaluationError(
            "Held-out evaluation sample plan is invalid."
        )
    if (
        not isinstance(code_counts, dict)
        or set(code_counts) != set(FINDING_TARGETS)
        or any(
            isinstance(item, bool)
            or not isinstance(item, int)
            or item < 1
            for item in code_counts.values()
        )
    ):
        raise HeldOutEvaluationError(
            "Held-out evaluation finding-code coverage plan is invalid."
        )
    return {
        "unit_definition": HELD_OUT_UNIT_DEFINITION,
        "counting_rule": "one_story_premise_cluster_per_unit",
        "min_independent_units": dict(counts),
        "min_independent_units_by_finding_code": {
            code: code_counts[code] for code in sorted(FINDING_TARGETS)
        },
    }


def _validate_qualification_rules(value):
    if (
        not isinstance(value, dict)
        or set(value) != _QUALIFICATION_RULE_FIELDS
        or value.get("confidence_method")
        != "one_sided_exact_binomial_95"
        or value.get("clean_false_positive_upper_bound") != 0.05
        or value.get("require_zero_missing_results") is not True
        or value.get("require_zero_abstained_results") is not True
        or value.get("require_zero_verdict_mismatches") is not True
    ):
        raise HeldOutEvaluationError(
            "Held-out evaluation qualification rules are invalid."
        )
    bounds = value.get("severity_recall_lower_bounds")
    if (
        not isinstance(bounds, dict)
        or set(bounds) != set(_SEVERITY_THRESHOLDS)
        or any(
            isinstance(item, bool)
            or not isinstance(item, (int, float))
            or not math.isfinite(item)
            or item != _SEVERITY_THRESHOLDS[name]
            for name, item in bounds.items()
        )
    ):
        raise HeldOutEvaluationError(
            "Held-out evaluation qualification rules are invalid."
        )
    return {
        "confidence_method": "one_sided_exact_binomial_95",
        "severity_recall_lower_bounds": dict(_SEVERITY_THRESHOLDS),
        "clean_false_positive_upper_bound": 0.05,
        "require_zero_missing_results": True,
        "require_zero_abstained_results": True,
        "require_zero_verdict_mismatches": True,
    }


def _timestamp_utc(value, field):
    if not isinstance(value, str) or not value.endswith("Z") or len(value) > 64:
        raise HeldOutEvaluationError(f"{field} must be a UTC timestamp.")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise HeldOutEvaluationError(f"{field} must be a UTC timestamp.") from exc
    if parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise HeldOutEvaluationError(f"{field} must be a UTC timestamp.")
    return parsed


def _validate_review_context(value) -> dict:
    if not isinstance(value, dict) or set(value) != _REVIEW_CONTEXT_FIELDS:
        raise HeldOutEvaluationError(
            "Held-out case review context fields are invalid."
        )
    normalized = {}
    for field_name in sorted(_REVIEW_CONTEXT_FIELDS):
        rows = value[field_name]
        if not isinstance(rows, list) or len(rows) > 32:
            raise HeldOutEvaluationError(
                "Held-out case review context is invalid."
            )
        entries = []
        for row in rows:
            if (
                not isinstance(row, str)
                or not row.strip()
                or len(row) > 2048
            ):
                raise HeldOutEvaluationError(
                    "Held-out case review context is invalid."
                )
            entries.append(row.strip())
        normalized[field_name] = entries
    if len(json.dumps(normalized, ensure_ascii=False).encode("utf-8")) > 16384:
        raise HeldOutEvaluationError(
            "Held-out case review context exceeds its size limit."
        )
    return normalized


def _utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def validate_held_out_packet(packet) -> dict:
    packet_schema = packet.get("schema") if isinstance(packet, dict) else None
    if (
        not isinstance(packet, dict)
        or set(packet) != _PACKET_FIELDS
        or packet_schema
        not in {HELD_OUT_PACKET_SCHEMA, HELD_OUT_PACKET_V2_SCHEMA}
        or packet.get("split") != "held_out"
        or packet.get("unit_definition") != HELD_OUT_UNIT_DEFINITION
        or not isinstance(packet.get("packet_id"), str)
        or not _CASE_ID.fullmatch(packet["packet_id"])
    ):
        raise HeldOutEvaluationError(
            "Only a versioned held-out packet with declared units is supported."
        )
    try:
        cases = _index_cases(packet["cases"], label="Held-out packet")
    except ApiL2EvaluationError as exc:
        raise HeldOutEvaluationError("Held-out packet cases are invalid.") from exc
    for case in cases.values():
        expected_case_fields = {"id", "unit_id", "source", "candidate"}
        if packet_schema == HELD_OUT_PACKET_SCHEMA:
            expected_case_fields.add("context")
        if (
            set(case) != expected_case_fields
            or not isinstance(case.get("unit_id"), str)
            or not _UNIT_ID.fullmatch(case["unit_id"])
            or not _valid_text_object(case.get("source"))
            or not _valid_text_object(case.get("candidate"))
        ):
            raise HeldOutEvaluationError("Held-out packet case fields are invalid.")
        if packet_schema == HELD_OUT_PACKET_SCHEMA:
            _validate_review_context(case.get("context"))
    _validate_generation_manifest(
        packet["generation_manifest"],
        cases,
        packet_schema=packet_schema,
    )
    try:
        canonical_sha256(packet)
    except HeldOutEvaluationError:
        raise
    return cases


def _validate_generation_manifest(
    manifest,
    packet_cases,
    *,
    packet_schema,
) -> None:
    expected_manifest_schema = (
        HELD_OUT_GENERATION_MANIFEST_SCHEMA
        if packet_schema == HELD_OUT_PACKET_SCHEMA
        else HELD_OUT_GENERATION_MANIFEST_V1_SCHEMA
    )
    if (
        not isinstance(manifest, dict)
        or set(manifest) != _GENERATION_MANIFEST_FIELDS
        or manifest.get("schema") != expected_manifest_schema
        or not _valid_digest(manifest.get("generator_route_sha256"))
        or not _valid_digest(manifest.get("generator_prompt_sha256"))
        or not _valid_digest(manifest.get("generator_config_sha256"))
        or not isinstance(manifest.get("units"), list)
    ):
        raise HeldOutEvaluationError("Held-out generation manifest is invalid.")
    try:
        route = _validate_l2_route(
            manifest["generator_route"], "Held-out generator"
        )
    except (HeldOutEvaluationError, KeyError, TypeError) as exc:
        raise HeldOutEvaluationError(
            "Held-out generation manifest route is invalid."
        ) from exc
    if canonical_sha256(route) != manifest["generator_route_sha256"]:
        raise HeldOutEvaluationError(
            "Held-out generation manifest route digest does not match."
        )

    cases_by_unit = defaultdict(list)
    for case in packet_cases.values():
        cases_by_unit[case["unit_id"]].append(case)
    rows = manifest["units"]
    if len(rows) != len(cases_by_unit):
        raise HeldOutEvaluationError(
            "Held-out generation manifest unit coverage is incomplete."
        )
    expected_units = sorted(cases_by_unit)
    seen_units = []
    seen_premises = set()
    for row in rows:
        if (
            not isinstance(row, dict)
            or set(row) != _GENERATION_UNIT_FIELDS
            or not isinstance(row.get("unit_id"), str)
            or not _UNIT_ID.fullmatch(row["unit_id"])
            or not isinstance(row.get("premise"), str)
            or not row["premise"].strip()
            or len(row["premise"]) > 4096
            or not _valid_digest(row.get("generation_request_sha256"))
            or not isinstance(row.get("case_ids"), list)
            or not _valid_digest(row.get("generated_content_sha256"))
        ):
            raise HeldOutEvaluationError(
                "Held-out generation manifest unit is invalid."
            )
        unit_id = row["unit_id"]
        seen_units.append(unit_id)
        normalized_premise = _normalized_story_premise(row["premise"])
        if normalized_premise in seen_premises:
            raise HeldOutEvaluationError(
                "Held-out generation manifest repeats a story premise."
            )
        seen_premises.add(normalized_premise)
        unit_cases = sorted(
            cases_by_unit.get(unit_id, []), key=lambda item: item["id"]
        )
        expected_case_ids = [case["id"] for case in unit_cases]
        if (
            not unit_cases
            or row["case_ids"] != expected_case_ids
            or len(row["case_ids"]) != len(set(row["case_ids"]))
        ):
            raise HeldOutEvaluationError(
                "Held-out generation manifest case coverage is invalid."
            )
        content = []
        for case in unit_cases:
            content_row = {
                "id": case["id"],
                "source": case["source"],
                "candidate": case["candidate"],
            }
            if packet_schema == HELD_OUT_PACKET_SCHEMA:
                content_row["context"] = case["context"]
            content.append(content_row)
        if canonical_sha256(content) != row["generated_content_sha256"]:
            raise HeldOutEvaluationError(
                "Held-out generation manifest content digest does not match."
            )
    if seen_units != expected_units:
        raise HeldOutEvaluationError(
            "Held-out generation manifest units must be unique and sorted."
        )


def _validate_config(config):
    if (
        isinstance(config, dict)
        and "policy_sha256" in config
        and config.get("policy_sha256") != REVIEW_POLICY_SHA256
    ):
        raise HeldOutEvaluationError(
            "Held-out evaluation config review policy digest is invalid."
        )
    if (
        not isinstance(config, dict)
        or set(config) != _CONFIG_FIELDS
        or config.get("schema") != EVALUATION_CONFIG_SCHEMA
        or not isinstance(config.get("config_id"), str)
        or not _CASE_ID.fullmatch(config["config_id"])
        or not _valid_digest(config.get("policy_sha256"))
        or config.get("policy_sha256") != REVIEW_POLICY_SHA256
        or config.get("taxonomy_sha256") != TAXONOMY_SHA256
        or config.get("reviewer_prompt_sha256") != REVIEWER_PROMPT_SHA256
        or not isinstance(config.get("parameters"), dict)
    ):
        raise HeldOutEvaluationError("Held-out evaluation config is invalid.")
    route = _validate_l2_route(config["route"], "Held-out evaluation")
    parameters = _validate_evaluation_parameters(
        config["parameters"],
        "Held-out evaluation",
    )
    stages = {
        name: _validate_frozen_stage(name, config["stages"][name])
        for name in _EVALUATION_STAGE_NAMES
    }
    if stages["reviewer"]["route"] != route:
        raise HeldOutEvaluationError(
            "Held-out evaluation reviewer route binding is inconsistent."
        )
    if stages["reviewer"]["parameters"] != parameters:
        raise HeldOutEvaluationError(
            "Held-out evaluation reviewer parameters are inconsistent."
        )
    normalized = dict(config)
    normalized["route"] = route
    normalized["parameters"] = parameters
    normalized["stages"] = stages
    normalized["sample_plan"] = _validate_sample_plan(
        config["sample_plan"]
    )
    normalized["qualification_rules"] = _validate_qualification_rules(
        config["qualification_rules"]
    )
    config_sha256 = canonical_sha256(normalized)
    return normalized, config_sha256, canonical_sha256(route)


def _require_qualification_packet(packet) -> dict:
    cases = validate_held_out_packet(packet)
    if packet["schema"] != HELD_OUT_PACKET_SCHEMA:
        raise HeldOutEvaluationError(
            "Held-out qualification requires packet v3 review context."
        )
    return cases


def build_held_out_reviewer_requests(packet, evaluation_config) -> list[dict]:
    cases = validate_held_out_packet(packet)
    config, config_sha256, route_sha256 = _validate_config(evaluation_config)
    manifest_route_sha256 = packet["generation_manifest"][
        "generator_route_sha256"
    ]
    if manifest_route_sha256 == route_sha256:
        raise HeldOutEvaluationError(
            "Held-out generator and reviewer routes must be distinct."
        )
    requests = []
    for case_id in sorted(cases):
        case = cases[case_id]
        public_case = {
            "id": case_id,
            "source": case["source"],
            "candidate": case["candidate"],
        }
        if "context" in case:
            public_case["context"] = case["context"]
        request = {
            "schema": HELD_OUT_REVIEW_REQUEST_SCHEMA,
            "split": "held_out",
            "case_id": case_id,
            "case_sha256": canonical_sha256(public_case),
            "evaluation_config_sha256": config_sha256,
            "route_sha256": route_sha256,
            "policy_id": REVIEW_POLICY_ID,
            "policy_sha256": config["policy_sha256"],
            "taxonomy_id": TAXONOMY_ID,
            "taxonomy_sha256": TAXONOMY_SHA256,
            "reviewer_result_schema": HELD_OUT_REVIEW_RESULT_SCHEMA,
            "reviewer_prompt_sha256": REVIEWER_PROMPT_SHA256,
            "task": _REVIEWER_TASK,
            "review_stages": list(REVIEW_STAGES),
            "publication_check_names": list(_REVIEW_CHECKS),
            "verdict_levels": sorted(VERDICTS),
            "optimization_potential_levels": sorted(
                OPTIMIZATION_POTENTIALS
            ),
            "finding_codes": FINDING_TARGETS,
            "severity_definitions": SEVERITY_GUIDANCE,
            "severity_levels": sorted(SEVERITIES),
            "anchor_format": (
                "source.title, candidate.title, source.paragraphs.N, "
                "candidate.paragraphs.N"
            ),
            "case": {
                "source": case["source"],
                "candidate": case["candidate"],
                **(
                    {"context": case["context"]}
                    if "context" in case
                    else {}
                ),
            },
        }
        request["request_sha256"] = canonical_sha256(request)
        requests.append(request)
    return requests


def _validate_verdict_maps(row, packet_case, label):
    if (
        not isinstance(row.get("stage_verdicts"), dict)
        or set(row["stage_verdicts"]) != set(REVIEW_STAGES)
        or any(
            not isinstance(value, str) or value not in VERDICTS
            for value in row["stage_verdicts"].values()
        )
        or not isinstance(row.get("publication_checks"), dict)
        or set(row["publication_checks"]) != set(_REVIEW_CHECKS)
        or any(
            not isinstance(value, str) or value not in VERDICTS
            for value in row["publication_checks"].values()
        )
        or row["publication_checks"].get("sensitive_content") != "inconclusive"
    ):
        raise HeldOutEvaluationError(f"{label} verdict maps are invalid.")


def _validate_reviewer_result(row, case, request, config):
    if (
        not isinstance(row, dict)
        or set(row) != _REVIEW_RESULT_FIELDS
        or row.get("schema") != HELD_OUT_REVIEW_RESULT_SCHEMA
        or row.get("case_id") != case["id"]
        or row.get("case_sha256") != request["case_sha256"]
        or row.get("request_sha256") != request["request_sha256"]
        or row.get("evaluation_config_sha256")
        != request["evaluation_config_sha256"]
        or row.get("route_sha256") != request["route_sha256"]
        or row.get("policy_sha256") != config["policy_sha256"]
        or row.get("taxonomy_id") != TAXONOMY_ID
        or row.get("taxonomy_sha256") != TAXONOMY_SHA256
        or not isinstance(row.get("status"), str)
        or row["status"] not in {"reviewed", "abstain"}
        or not isinstance(row.get("optimization_potential"), str)
        or row["optimization_potential"] not in OPTIMIZATION_POTENTIALS
        or not isinstance(row.get("findings"), list)
        or len(row["findings"]) > 128
    ):
        raise HeldOutEvaluationError("Held-out reviewer result fields are invalid.")
    _validate_verdict_maps(row, case, "Held-out reviewer result")
    normalized_findings = []
    seen = set()
    for finding in row["findings"]:
        if (
            not isinstance(finding, dict)
            or set(finding) != {"code", "severity", "anchor"}
            or not isinstance(finding.get("code"), str)
            or finding["code"] not in FINDING_TARGETS
            or not isinstance(finding.get("severity"), str)
            or finding["severity"] not in SEVERITIES
        ):
            raise HeldOutEvaluationError("Held-out reviewer finding is invalid.")
        try:
            _validate_anchor(finding["anchor"], case)
        except ApiL2EvaluationError as exc:
            raise HeldOutEvaluationError(
                "Held-out reviewer finding anchor is invalid."
            ) from exc
        normalized = {
            "code": finding["code"],
            "severity": finding["severity"],
            "anchor": finding["anchor"],
        }
        identity = tuple(normalized.values())
        if identity in seen:
            raise HeldOutEvaluationError(
                "Held-out reviewer result has duplicate findings."
            )
        seen.add(identity)
        normalized_findings.append(normalized)
    try:
        _validate_mapped_failure_verdicts(
            [finding["code"] for finding in normalized_findings],
            row["stage_verdicts"],
            row["publication_checks"],
        )
    except ApiL2EvaluationError as exc:
        raise HeldOutEvaluationError(
            "Held-out reviewer findings conflict with verdicts."
        ) from exc
    verdicts = (
        list(row["stage_verdicts"].values())
        + list(row["publication_checks"].values())
    )
    if row["status"] == "abstain" and (
        normalized_findings or any(value != "inconclusive" for value in verdicts)
    ):
        raise HeldOutEvaluationError(
            "Abstaining held-out results require inconclusive verdicts."
        )
    if row["status"] == "reviewed" and all(
        value == "inconclusive" for value in verdicts
    ):
        raise HeldOutEvaluationError(
            "All-inconclusive held-out results must abstain."
        )
    normalized_row = dict(row)
    normalized_row["stage_verdicts"] = dict(row["stage_verdicts"])
    normalized_row["publication_checks"] = dict(row["publication_checks"])
    normalized_row["findings"] = normalized_findings
    return normalized_row


def _validated_results(packet, config, rows):
    if not isinstance(rows, list):
        raise HeldOutEvaluationError("Held-out reviewer results must be a list.")
    packet_cases = validate_held_out_packet(packet)
    requests = {
        request["case_id"]: request
        for request in build_held_out_reviewer_requests(packet, config)
    }
    indexed = {}
    for row in rows:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("case_id"), str)
            or not _CASE_ID.fullmatch(row["case_id"])
            or row["case_id"] in indexed
            or row["case_id"] not in packet_cases
        ):
            raise HeldOutEvaluationError(
                "Held-out reviewer results contain an unknown or duplicate case."
            )
        case = packet_cases[row["case_id"]]
        indexed[row["case_id"]] = _validate_reviewer_result(
            row, case, requests[row["case_id"]], config
        )
    return indexed


def _create_exclusive_json(path, value, label, *, exists_message=None):
    target = Path(path)
    try:
        encoded = json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        descriptor = os.open(
            str(target),
            os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0),
            0o600,
        )
    except FileExistsError as exc:
        raise HeldOutEvaluationError(
            exists_message or f"{label} already exists."
        ) from exc
    except (OSError, TypeError, ValueError) as exc:
        raise HeldOutEvaluationError(f"{label} could not be created.") from exc
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as exc:
        raise HeldOutEvaluationError(f"{label} could not be completed.") from exc


def lock_held_out_results(
    packet,
    evaluation_config,
    results_path,
    lock_path,
) -> tuple[str, str]:
    packet_cases = _require_qualification_packet(packet)
    config, config_sha256, route_sha256 = _validate_config(evaluation_config)
    rows = _read_json(results_path, "Held-out reviewer results")
    _validated_results(packet, config, rows)
    packet_sha256 = canonical_sha256(packet)
    results_sha256 = canonical_sha256(rows)
    lock_record = {
        "schema": HELD_OUT_RESULTS_LOCK_SCHEMA,
        "packet_sha256": packet_sha256,
        "evaluation_config_sha256": config_sha256,
        "route_sha256": route_sha256,
        "policy_sha256": config["policy_sha256"],
        "results_sha256": results_sha256,
        "result_count": len(rows),
        "locked_at_utc": _utc_now(),
    }
    _create_exclusive_json(lock_path, lock_record, "Held-out results lock")
    return packet_sha256, results_sha256


def _validate_results_lock(
    record,
    packet_sha256,
    config,
    config_sha256,
    route_sha256,
    results_sha256,
    result_count,
):
    if (
        not isinstance(record, dict)
        or set(record) != _RESULTS_LOCK_FIELDS
        or record.get("schema") != HELD_OUT_RESULTS_LOCK_SCHEMA
        or record.get("packet_sha256") != packet_sha256
        or record.get("evaluation_config_sha256") != config_sha256
        or record.get("route_sha256") != route_sha256
        or record.get("policy_sha256") != config["policy_sha256"]
        or record.get("results_sha256") != results_sha256
        or type(record.get("result_count")) is not int
        or record["result_count"] != result_count
    ):
        raise HeldOutEvaluationError(
            "Held-out reviewer results do not match their lock."
        )
    _timestamp_utc(record.get("locked_at_utc"), "locked_at_utc")


def _validate_key(key, packet_cases, packet_sha256):
    if not isinstance(key, dict) or "independence_audit" not in key:
        raise HeldOutEvaluationError(
            "Held-out whole-packet independence audit is required."
        )
    if (
        not isinstance(key, dict)
        or set(key) != _KEY_FIELDS
        or key.get("schema") != HELD_OUT_KEY_SCHEMA
        or key.get("split") != "held_out"
        or not isinstance(key.get("key_id"), str)
        or not _CASE_ID.fullmatch(key["key_id"])
        or not isinstance(key.get("notice"), str)
        or not key["notice"]
        or len(key["notice"]) > 1024
        or key.get("taxonomy_id") != TAXONOMY_ID
        or key.get("taxonomy_sha256") != TAXONOMY_SHA256
        or key.get("packet_content_sha256") != packet_sha256
        or not _valid_digest(key.get("adjudicator_prompt_sha256"))
        or not _valid_digest(key.get("adjudicator_requests_sha256"))
        or not _valid_digest(key.get("adjudicator_config_sha256"))
        or key.get("adjudication_mode") != "api_blind"
        or not _valid_digest(key.get("adjudicator_route_sha256"))
        or key.get("blind_to_reviewer_results") is not True
    ):
        raise HeldOutEvaluationError(
            "Only a packet-bound, API-adjudicated held-out key is supported."
        )
    adjudicator_route = _validate_l2_route(
        key["adjudicator_route"], "Held-out adjudicator"
    )
    if canonical_sha256(adjudicator_route) != key["adjudicator_route_sha256"]:
        raise HeldOutEvaluationError(
            "Held-out adjudicator route digest does not match."
        )
    try:
        key_cases = _index_cases(key["cases"], label="Held-out answer key")
    except (ApiL2EvaluationError, KeyError) as exc:
        raise HeldOutEvaluationError("Held-out answer key cases are invalid.") from exc
    if key_cases.keys() != packet_cases.keys():
        raise HeldOutEvaluationError(
            "Held-out packet and key case IDs do not match."
        )
    packet_units = {
        case["unit_id"] for case in packet_cases.values()
    }
    audit = key["independence_audit"]
    if (
        not isinstance(audit, dict)
        or set(audit) != _INDEPENDENCE_AUDIT_FIELDS
        or audit.get("schema") != HELD_OUT_INDEPENDENCE_AUDIT_SCHEMA
        or audit.get("packet_content_sha256") != packet_sha256
        or not _valid_digest(audit.get("request_sha256"))
        or not _valid_digest(audit.get("audit_config_sha256"))
        or not _valid_digest(audit.get("audit_prompt_sha256"))
        or not _valid_digest(audit.get("audit_route_sha256"))
        or audit.get("audit_route_sha256") != key["adjudicator_route_sha256"]
        or audit.get("unit_ids") != sorted(packet_units)
        or audit.get("blind_to_reviewer_results") is not True
        or audit.get("independent") is not True
        or not isinstance(audit.get("basis"), str)
        or not audit["basis"].strip()
        or len(audit["basis"]) > 2048
        or audit.get("duplicate_groups") != []
    ):
        raise HeldOutEvaluationError(
            "Held-out whole-packet independence audit is invalid."
        )
    try:
        audit_route = _validate_l2_route(
            audit["audit_route"], "Held-out independence audit"
        )
    except (HeldOutEvaluationError, KeyError, TypeError) as exc:
        raise HeldOutEvaluationError(
            "Held-out independence audit route is invalid."
        ) from exc
    if (
        audit_route != adjudicator_route
        or canonical_sha256(audit_route) != audit["audit_route_sha256"]
    ):
        raise HeldOutEvaluationError(
            "Held-out independence audit route binding does not match."
        )
    adjudications = key["unit_adjudications"]
    if not isinstance(adjudications, list) or len(adjudications) != len(packet_units):
        raise HeldOutEvaluationError(
            "Held-out independent-unit adjudications are incomplete."
        )
    seen_units = set()
    for row in adjudications:
        if (
            not isinstance(row, dict)
            or set(row)
            != {"unit_id", "independent", "basis", "request_sha256"}
            or not isinstance(row.get("unit_id"), str)
            or row["unit_id"] not in packet_units
            or row["unit_id"] in seen_units
            or row.get("independent") is not True
            or not isinstance(row.get("basis"), str)
            or not row["basis"].strip()
            or len(row["basis"]) > 1024
            or not _valid_digest(row.get("request_sha256"))
        ):
            raise HeldOutEvaluationError(
                "Held-out independent-unit adjudication is invalid."
            )
        seen_units.add(row["unit_id"])
    request_bindings = sorted(
        [
            {
                "unit_id": row["unit_id"],
                "request_sha256": row["request_sha256"],
            }
            for row in adjudications
        ],
        key=lambda row: row["unit_id"],
    )
    if canonical_sha256(request_bindings) != key["adjudicator_requests_sha256"]:
        raise HeldOutEvaluationError(
            "Held-out adjudicator request digest does not match."
        )
    gold = {}
    for case_id, row in key_cases.items():
        if (
            set(row) != _KEY_CASE_FIELDS
            or not isinstance(row.get("findings"), list)
            or len(row["findings"]) > 128
            or not isinstance(row.get("adjudication_note"), str)
            or not row["adjudication_note"].strip()
            or len(row["adjudication_note"]) > 4096
        ):
            raise HeldOutEvaluationError("Held-out answer key case is invalid.")
        _validate_verdict_maps(row, packet_cases[case_id], "Held-out answer key")
        normalized_findings = set()
        for finding in row["findings"]:
            if (
                not isinstance(finding, dict)
                or set(finding) != {"code", "severity", "anchor"}
                or not isinstance(finding.get("code"), str)
                or finding["code"] not in FINDING_TARGETS
                or not isinstance(finding.get("severity"), str)
                or finding["severity"] not in SEVERITIES
            ):
                raise HeldOutEvaluationError("Held-out gold finding is invalid.")
            try:
                _validate_anchor(finding["anchor"], packet_cases[case_id])
            except ApiL2EvaluationError as exc:
                raise HeldOutEvaluationError(
                    "Held-out gold finding anchor is invalid."
                ) from exc
            normalized_findings.add(
                (finding["code"], finding["severity"], finding["anchor"])
            )
        if len(normalized_findings) != len(row["findings"]):
            raise HeldOutEvaluationError("Held-out answer key has duplicate findings.")
        try:
            _validate_mapped_failure_verdicts(
                [code for code, _, _ in normalized_findings],
                row["stage_verdicts"],
                row["publication_checks"],
            )
        except ApiL2EvaluationError as exc:
            raise HeldOutEvaluationError(
                "Held-out gold findings conflict with adjudicated verdicts."
            ) from exc
        gold[case_id] = {
            "findings": normalized_findings,
            "stage_verdicts": dict(row["stage_verdicts"]),
            "publication_checks": dict(row["publication_checks"]),
        }
    return gold


def summarize_held_out_assignments(packet, key) -> dict:
    """Return a non-authoritative structural summary of packet and blind key."""
    if key is None:
        raise HeldOutEvaluationError("A held-out answer key is required.")
    packet_cases = validate_held_out_packet(packet)
    packet_sha256 = canonical_sha256(packet)
    gold = _validate_key(key, packet_cases, packet_sha256)
    manifest_units = {
        row["unit_id"]: row
        for row in packet["generation_manifest"]["units"]
    }
    context_by_code = {
        "continuity.context_conflict": "story_facts",
        "format.structure_mismatch": "format_rules",
        "terminology.inconsistent_or_wrong": "glossary",
        "style.character_voice_mismatch": "character_voice_guides",
        "style.narrative_voice_mismatch": "narrative_style_guides",
    }
    cases_by_unit = defaultdict(list)
    severity_units = {severity: set() for severity in SEVERITIES}
    code_units = {code: set() for code in FINDING_TARGETS}
    severity_code_units = {
        severity: {code: set() for code in FINDING_TARGETS}
        for severity in SEVERITIES
    }
    clean_units = set()

    for case_id, case in packet_cases.items():
        findings = sorted(
            gold[case_id]["findings"],
            key=lambda finding: (finding[0], finding[1], finding[2]),
        )
        for code, severity, _anchor in findings:
            context_field = context_by_code.get(code)
            if context_field and not case.get("context", {}).get(context_field):
                raise HeldOutEvaluationError(
                    "Held-out gold finding is missing required context."
                )
            severity_units[severity].add(case["unit_id"])
            code_units[code].add(case["unit_id"])
            severity_code_units[severity][code].add(case["unit_id"])
        cases_by_unit[case["unit_id"]].append(
            {
                "case_id": case_id,
                "gold_findings": [
                    {
                        "code": code,
                        "severity": severity,
                        "anchor": anchor,
                    }
                    for code, severity, anchor in findings
                ],
                "context_field_presence": {
                    field: bool(case.get("context", {}).get(field))
                    for field in _REVIEW_CONTEXT_FIELDS
                },
            }
        )
    units = sorted(cases_by_unit)
    for unit_id in units:
        if not any(
            case_row["gold_findings"]
            for case_row in cases_by_unit[unit_id]
        ):
            clean_units.add(unit_id)

    return {
        "packet_id": packet["packet_id"],
        "packet_content_sha256": packet_sha256,
        "key_id": key["key_id"],
        "independence_audit_sha256": canonical_sha256(
            key["independence_audit"]
        ),
        "units": [
            {
                "unit_id": unit_id,
                "premise_sha256": hashlib.sha256(
                    _normalized_story_premise(
                        manifest_units[unit_id]["premise"]
                    ).encode("utf-8")
                ).hexdigest(),
                "generation_request_sha256": manifest_units[unit_id][
                    "generation_request_sha256"
                ],
                "generated_content_sha256": manifest_units[unit_id][
                    "generated_content_sha256"
                ],
                "case_ids": sorted(
                    row["case_id"] for row in cases_by_unit[unit_id]
                ),
                "cases": sorted(
                    cases_by_unit[unit_id],
                    key=lambda row: row["case_id"],
                ),
            }
            for unit_id in units
        ],
        "gold_strata": {
            "clean_units": sorted(clean_units),
            "severity_units": {
                severity: sorted(severity_units[severity])
                for severity in SEVERITIES
            },
            "code_units": {
                code: sorted(code_units[code])
                for code in sorted(FINDING_TARGETS)
            },
            "severity_code_overlap": {
                severity: {
                    code: sorted(severity_code_units[severity][code])
                    for code in sorted(FINDING_TARGETS)
                    if severity_code_units[severity][code]
                }
                for severity in SEVERITIES
            },
        },
    }


def _score_units(
    packet_cases,
    gold,
    results,
    minimum_code_units_by_code,
    minimum_units_by_stratum,
):
    cases_by_unit = defaultdict(list)
    for case_id, case in packet_cases.items():
        cases_by_unit[case["unit_id"]].append(case_id)
    case_count = len(cases_by_unit)
    missing = 0
    abstained = 0
    verdict_mismatches = 0
    clean_units = 0
    reviewed_clean_units = 0
    clean_false_positives = 0
    severity_counts = {
        severity: {"detected_units": 0, "eligible_units": 0}
        for severity in sorted(SEVERITIES)
    }
    finding_code_counts = {
        code: {"detected_units": 0, "eligible_units": 0}
        for code in sorted(FINDING_TARGETS)
    }
    for unit_case_ids in cases_by_unit.values():
        unit_missing = any(case_id not in results for case_id in unit_case_ids)
        unit_abstained = not unit_missing and any(
            results[case_id]["status"] == "abstain"
            for case_id in unit_case_ids
        )
        if unit_missing:
            missing += 1
        elif unit_abstained:
            abstained += 1
        mismatch = any(
            results[case_id]["status"] == "reviewed"
            and (
                results[case_id]["stage_verdicts"]
                != gold[case_id]["stage_verdicts"]
                or results[case_id]["publication_checks"]
                != gold[case_id]["publication_checks"]
            )
            for case_id in unit_case_ids
            if case_id in results
        )
        if mismatch:
            verdict_mismatches += 1
        unit_gold = {
            case_id: gold[case_id]["findings"] for case_id in unit_case_ids
        }
        unit_clean = not any(unit_gold.values())
        if unit_clean:
            clean_units += 1
            unit_reviewed = not unit_missing and not unit_abstained
            if unit_reviewed:
                reviewed_clean_units += 1
                if any(results[case_id]["findings"] for case_id in unit_case_ids):
                    clean_false_positives += 1
        for severity in severity_counts:
            expected = {
                (case_id, finding)
                for case_id in unit_case_ids
                for finding in unit_gold[case_id]
                if finding[1] == severity
            }
            if not expected:
                continue
            severity_counts[severity]["eligible_units"] += 1
            detected = all(
                case_id in results
                and results[case_id]["status"] == "reviewed"
                and finding in {
                    (
                        item["code"],
                        item["severity"],
                        item["anchor"],
                    )
                    for item in results[case_id]["findings"]
                }
                for case_id, finding in expected
            )
            if detected:
                severity_counts[severity]["detected_units"] += 1
        for code, counts in finding_code_counts.items():
            expected = {
                (case_id, finding)
                for case_id in unit_case_ids
                for finding in unit_gold[case_id]
                if finding[0] == code
            }
            if not expected:
                continue
            counts["eligible_units"] += 1
            detected = all(
                case_id in results
                and results[case_id]["status"] == "reviewed"
                and finding in {
                    (
                        item["code"],
                        item["severity"],
                        item["anchor"],
                    )
                    for item in results[case_id]["findings"]
                }
                for case_id, finding in expected
            )
            if detected:
                counts["detected_units"] += 1
    if (
        not case_count
        or not clean_units
        or any(
            not values["eligible_units"] for values in severity_counts.values()
        )
    ):
        raise HeldOutEvaluationError(
            "Held-out packet needs clean and positive units for every severity."
        )
    if (
        not isinstance(minimum_units_by_stratum, dict)
        or set(minimum_units_by_stratum)
        != {"severe", "major", "minor", "clean"}
        or any(
            isinstance(value, bool)
            or not isinstance(value, int)
            or value < 1
            for value in minimum_units_by_stratum.values()
        )
        or any(
            severity_counts[severity]["eligible_units"]
            < minimum_units_by_stratum[severity]
            for severity in severity_counts
        )
        or clean_units < minimum_units_by_stratum["clean"]
    ):
        raise HeldOutEvaluationError(
            "Held-out packet does not meet configured sample minima."
        )
    if (
        not isinstance(minimum_code_units_by_code, dict)
        or set(minimum_code_units_by_code) != set(FINDING_TARGETS)
        or any(
            finding_code_counts[code]["eligible_units"]
            < minimum_code_units_by_code[code]
            for code in FINDING_TARGETS
        )
    ):
        raise HeldOutEvaluationError(
            "Held-out packet needs independent positive units for every finding code."
        )
    return {
        "case_count": case_count,
        "missing_result_count": missing,
        "abstained_result_count": abstained,
        "mapped_verdict_mismatch_count": verdict_mismatches,
        "severity_counts": severity_counts,
        "finding_code_counts": finding_code_counts,
        "clean_case_count": clean_units,
        "clean_case_reviewed_count": reviewed_clean_units,
        "clean_case_false_positive_count": clean_false_positives,
    }


def _consumption_path(state_dir, packet_sha256, config_sha256):
    directory = Path(state_dir)
    if not directory.is_dir():
        raise HeldOutEvaluationError(
            "Held-out evaluation state directory must already exist."
        )
    return directory / (
        f"api-l2-{packet_sha256}-{config_sha256}.consumed.json"
    )


def _evaluation_path(consumed_path):
    return Path(consumed_path).with_name(
        Path(consumed_path).name.replace(
            ".consumed.json", ".evaluation.json"
        )
    )


def _validate_consumption_record(
    record,
    packet_sha256,
    config,
    config_sha256,
    route_sha256,
    results_sha256,
):
    if (
        not isinstance(record, dict)
        or set(record) != _CONSUMPTION_FIELDS
        or record.get("schema") != HELD_OUT_CONSUMPTION_SCHEMA
        or record.get("packet_sha256") != packet_sha256
        or record.get("evaluation_config_sha256") != config_sha256
        or record.get("route_sha256") != route_sha256
        or record.get("policy_sha256") != config["policy_sha256"]
        or record.get("results_sha256") != results_sha256
    ):
        raise HeldOutEvaluationError(
            "Held-out consumption record does not match the frozen inputs."
        )
    _timestamp_utc(record.get("claimed_at_utc"), "claimed_at_utc")


def load_saved_held_out_evaluation(
    packet,
    evaluation_config,
    results_path,
    results_lock_path,
    state_dir,
) -> dict:
    packet_cases = _require_qualification_packet(packet)
    config, config_sha256, route_sha256 = _validate_config(evaluation_config)
    packet_sha256 = canonical_sha256(packet)
    results_rows = _read_json(results_path, "Held-out reviewer results")
    _validated_results(packet, config, results_rows)
    results_sha256 = canonical_sha256(results_rows)
    lock_record = _read_json(results_lock_path, "Held-out results lock")
    _validate_results_lock(
        lock_record,
        packet_sha256,
        config,
        config_sha256,
        route_sha256,
        results_sha256,
        len(results_rows),
    )
    consumed_path = _consumption_path(
        state_dir, packet_sha256, config_sha256
    )
    consumption_record = _read_json(
        consumed_path, "Held-out evaluation consumption record"
    )
    _validate_consumption_record(
        consumption_record,
        packet_sha256,
        config,
        config_sha256,
        route_sha256,
        results_sha256,
    )
    evaluation = _read_json(
        _evaluation_path(consumed_path),
        "Saved held-out evaluation",
    )
    try:
        normalized = _validate_held_out_evaluation(evaluation)
    except RouteQualificationReportError as exc:
        raise HeldOutEvaluationError(
            "Saved held-out evaluation is invalid."
        ) from exc
    expected_bindings = {
        "schema": HELD_OUT_EVALUATION_SCHEMA,
        "split": "held_out",
        "route": config["route"],
        "policy_sha256": config["policy_sha256"],
        "taxonomy_sha256": TAXONOMY_SHA256,
        "evaluation_config_sha256": config_sha256,
        "held_out_packet_sha256": packet_sha256,
        "held_out_results_sha256": results_sha256,
    }
    if any(normalized[field] != value for field, value in expected_bindings.items()):
        raise HeldOutEvaluationError(
            "Saved held-out evaluation has stale input bindings."
        )
    return normalized


def score_held_out_once(
    packet,
    evaluation_config,
    results_path,
    results_lock_path,
    key_path,
    state_dir,
) -> dict:
    packet_cases = _require_qualification_packet(packet)
    config, config_sha256, route_sha256 = _validate_config(evaluation_config)
    packet_sha256 = canonical_sha256(packet)
    results_rows = _read_json(results_path, "Held-out reviewer results")
    results = _validated_results(packet, config, results_rows)
    results_sha256 = canonical_sha256(results_rows)
    lock_record = _read_json(results_lock_path, "Held-out results lock")
    _validate_results_lock(
        lock_record,
        packet_sha256,
        config,
        config_sha256,
        route_sha256,
        results_sha256,
        len(results_rows),
    )
    consumption_record = {
        "schema": HELD_OUT_CONSUMPTION_SCHEMA,
        "packet_sha256": packet_sha256,
        "evaluation_config_sha256": config_sha256,
        "route_sha256": route_sha256,
        "policy_sha256": config["policy_sha256"],
        "results_sha256": results_sha256,
        "claimed_at_utc": _utc_now(),
    }
    consumed_path = _consumption_path(
        state_dir, packet_sha256, config_sha256
    )
    _create_exclusive_json(
        consumed_path,
        consumption_record,
        "Held-out evaluation opportunity",
        exists_message="Held-out evaluation was already consumed.",
    )

    key = _read_json(key_path, "Held-out answer key")
    try:
        gold = _validate_key(key, packet_cases, packet_sha256)
    except HeldOutEvaluationError:
        raise
    except (ApiL2EvaluationError, KeyError, TypeError) as exc:
        raise HeldOutEvaluationError("Held-out answer key is invalid.") from exc
    counts = _score_units(
        packet_cases,
        gold,
        results,
        config["sample_plan"]["min_independent_units_by_finding_code"],
        config["sample_plan"]["min_independent_units"],
    )
    evaluation = {
        "schema": HELD_OUT_EVALUATION_SCHEMA,
        "split": "held_out",
        "route": config["route"],
        "policy_sha256": config["policy_sha256"],
        "taxonomy_sha256": TAXONOMY_SHA256,
        "evaluation_config_sha256": config_sha256,
        "held_out_packet_sha256": packet_sha256,
        "held_out_key_sha256": canonical_sha256(key),
        "independence_audit_sha256": canonical_sha256(
            key["independence_audit"]
        ),
        "held_out_results_sha256": results_sha256,
        **counts,
    }
    _create_exclusive_json(
        _evaluation_path(consumed_path),
        evaluation,
        "Held-out evaluation result",
    )
    return evaluation
