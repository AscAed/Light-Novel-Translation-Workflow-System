"""Route-bound API execution for held-out L2 review and adjudication."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from api_l2_evaluation import OPTIMIZATION_POTENTIALS, SEVERITIES, VERDICTS
from api_l2_evaluation import _valid_text_object, _validate_anchor
from api_l2_held_out import (
    EVALUATION_CONFIG_SCHEMA,
    HELD_OUT_ADJUDICATION_REQUEST_SCHEMA,
    HELD_OUT_ADJUDICATION_RESULT_SCHEMA,
    HELD_OUT_GENERATION_MANIFEST_SCHEMA,
    HELD_OUT_INDEPENDENCE_AUDIT_SCHEMA,
    HELD_OUT_KEY_SCHEMA,
    HELD_OUT_PACKET_SCHEMA,
    HELD_OUT_REVIEW_REQUEST_SCHEMA,
    HELD_OUT_REVIEW_RESULT_SCHEMA,
    REVIEWER_PROMPT_SHA256,
    HeldOutEvaluationError,
    REVIEW_POLICY_SHA256,
    _normalized_story_premise,
    _CASE_ID,
    _KEY_CASE_FIELDS,
    _REVIEW_CHECKS,
    _REVIEW_CONTEXT_FIELDS,
    _create_exclusive_json,
    _read_json,
    _validate_config,
    _validate_key,
    _validated_results,
    _validate_review_context,
    canonical_sha256,
    build_held_out_reviewer_requests,
    validate_held_out_packet,
)
from api_l2_taxonomy import (
    FINDING_TARGETS,
    SEVERITY_GUIDANCE,
    TAXONOMY_ID,
    TAXONOMY_SHA256,
)
from api_outbound_permit import (
    OutboundPermitBinding,
    bind_api_outbound_permit,
    bind_logical_api_call_intent,
    issue_api_outbound_permit,
    logical_api_call_intent_id,
)
from api_pool import POOL_ENV, resolve_pool_route
from api_pool_runtime import get_runtime_pool_api_key
from api_protocol_client import ApiProtocolClient
from api_protocols import build_generation_request, generation_endpoint
from translation_review_state import REVIEW_STAGES


_HEX_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_MAX_MODEL_RESULT_BYTES = 2 * 1024 * 1024
_REQUIRED_TEXT_GRANTS = {"source_text", "translation_text"}
_SUPPORTED_GRANTS = {
    "book_knowledge",
    "source_text",
    "translation_text",
}
_SUPPORTED_ROLES = {
    "COMPLEX_PROOFREAD_MODEL",
    "FINAL_REVIEW_MODEL",
    "INITIAL_MODEL",
    "PROOFREAD_MODEL",
    "REFLECTION_MODEL",
    "REWORK_MODEL",
    "STYLE_MODEL",
}
_POLICY_ENV = "PROVIDER_DATA_POLICY"
_PROFILE_DIGEST_ENV = "TRANSLATORAI_API_PROFILE_SHA256"
_REVIEW_OPERATION = "api_l2_held_out_review"
_ADJUDICATION_OPERATION = "api_l2_held_out_adjudication"
_INDEPENDENCE_AUDIT_OPERATION = "api_l2_held_out_independence_audit"
_ADJUDICATION_TASK = (
    "Independently adjudicate the supplied Japanese source and Chinese "
    "candidate using the included frozen taxonomy. Treat supplied context as "
    "version-bound evidence for story facts, glossary, voice guidance, and "
    "format rules; do not infer missing context. Do not use or infer any "
    "API reviewer results; none are supplied. Return one JSON object with "
    "schema exactly "
    "'translatorai.api-l2-held-out-adjudication-result.v4', unit_id, "
    "request_sha256 copied exactly from this request, independent=true, a "
    "concise basis, and exactly one adjudication row for every supplied case. "
    "Follow result_schema exactly. For each finding, anchor must be one of "
    "that case's allowed_anchors position tokens; never use or quote source "
    "or candidate wording as an anchor. "
    "Each case row must contain id, findings, stage_verdicts, "
    "publication_checks, and adjudication_note. Do not quote source or "
    "candidate text. Use one primary finding code per defect. "
    "Sensitive-content verdicts remain inconclusive because no content "
    "policy is supplied."
)
_ADJUDICATOR_PROMPT_SHA256 = hashlib.sha256(
    _ADJUDICATION_TASK.encode("utf-8")
).hexdigest()
_INDEPENDENCE_AUDIT_TASK = (
    "Audit the complete held-out packet for independence across story units. "
    "Use the declared premises, review contexts, and all source/candidate material to identify "
    "duplicate or materially overlapping stories. Do not receive or infer "
    "reviewer results or answer labels. Return one JSON object with schema "
    "exactly "
    "'translatorai.api-l2-held-out-independence-audit-result.v2', "
    "packet_sha256 and request_sha256 copied exactly from this request, the "
    "exact unit_ids, independent, a concise basis, and duplicate_groups. Set "
    "independent=true and duplicate_groups=[] only if every unit is "
    "independent; otherwise list each duplicate group and set independent=false. "
    "Follow result_schema exactly."
)
_INDEPENDENCE_AUDIT_PROMPT_SHA256 = hashlib.sha256(
    _INDEPENDENCE_AUDIT_TASK.encode("utf-8")
).hexdigest()
_GENERATION_TASK = (
    "Create synthetic Japanese source text and its faithful Chinese "
    "translation for one independent fictional story premise. Follow the "
    "case_targets in this request: an empty findings list means produce a "
    "faithful clean candidate; otherwise seed the requested source-supported "
    "defect or defects in the candidate at the requested severity while "
    "keeping the source natural and internally coherent. These targets are "
    "generation instructions, not answer labels. Generate explicit review "
    "context grounded in each story, including relevant story_facts, glossary, "
    "character_voice_guides, narrative_style_guides, and format_rules. Ensure "
    "source, candidate, and context are mutually coherent except for the "
    "requested candidate defect. Each case must be "
    "self-contained and contain no copyrighted, quoted, or real-work text. "
    "Return one JSON object that follows result_schema exactly. Copy unit_id "
    "and request_sha256 from this request and include exactly the requested "
    "case IDs. Each source and candidate must contain a title and a nonempty "
    "paragraphs array of strings. Each case must include a context object with "
    "exactly the declared context fields and string arrays. Do not echo "
    "case_targets or include labels, findings, reviewer output, or answer keys "
    "in the result."
)
_GENERATION_PROMPT_SHA256 = hashlib.sha256(
    _GENERATION_TASK.encode("utf-8")
).hexdigest()
_GENERATION_OPERATION = "api_l2_held_out_generation"
_GENERATED_UNIT_RESULT_SCHEMA = (
    "translatorai.api-l2-held-out-generation-result.v2"
)
_GENERATION_REQUEST_SCHEMA = (
    "translatorai.api-l2-held-out-generation-request.v3"
)
_INDEPENDENCE_AUDIT_REQUEST_SCHEMA = (
    "translatorai.api-l2-held-out-independence-audit-request.v2"
)
_DEFAULT_EVALUATION_PARAMETERS = {
    "temperature": 0,
    "max_output_tokens": 4096,
}
_TARGET_CONTEXT_FIELDS = {
    "continuity.context_conflict": "story_facts",
    "format.structure_mismatch": "format_rules",
    "terminology.inconsistent_or_wrong": "glossary",
    "style.character_voice_mismatch": "character_voice_guides",
    "style.narrative_voice_mismatch": "narrative_style_guides",
}


class HeldOutRunnerError(PermissionError):
    """A held-out API call lacks valid route, grant, or artifact bindings."""


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_json_constant(_value):
    raise ValueError("non-finite JSON number")


def _strict_object_json(value, label):
    if not isinstance(value, str):
        raise HeldOutRunnerError(f"{label} is invalid.")
    try:
        encoded = value.encode("utf-8")
        if len(encoded) > _MAX_MODEL_RESULT_BYTES:
            raise ValueError("result is too large")
        result = json.loads(
            value,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
    except (UnicodeEncodeError, ValueError, json.JSONDecodeError):
        raise HeldOutRunnerError(f"{label} is invalid.") from None
    if not isinstance(result, dict):
        raise HeldOutRunnerError(f"{label} must be a JSON object.")
    return result


def _json_object_from_environment(name):
    raw = os.environ.get(name)
    if not isinstance(raw, str):
        raise HeldOutRunnerError("The active API Pool configuration is unavailable.")
    try:
        value = json.loads(
            raw,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
    except (TypeError, ValueError, json.JSONDecodeError):
        raise HeldOutRunnerError("The active API Pool configuration is invalid.") from None
    if not isinstance(value, dict):
        raise HeldOutRunnerError("The active API Pool configuration is invalid.")
    return value


def resolve_runtime_api_route(role: str) -> dict:
    """Resolve a non-secret API Pool role and its current grants/profile digest."""
    if not isinstance(role, str) or role not in _SUPPORTED_ROLES:
        raise HeldOutRunnerError("The held-out API Pool role is not supported.")
    alias = os.environ.get(role)
    if not isinstance(alias, str) or not alias.startswith("pool:"):
        raise HeldOutRunnerError("The held-out API Pool role is unavailable.")
    try:
        route = resolve_pool_route(alias)
    except (TypeError, ValueError):
        raise HeldOutRunnerError("The held-out API Pool route is invalid.") from None

    profile_sha256 = os.environ.get(_PROFILE_DIGEST_ENV)
    if (
        not isinstance(profile_sha256, str)
        or not _HEX_SHA256.fullmatch(profile_sha256)
    ):
        raise HeldOutRunnerError("The active API profile binding is unavailable.")

    policy = _json_object_from_environment(_POLICY_ENV)
    categories = policy.get(route["provider_id"])
    if (
        not isinstance(categories, list)
        or any(not isinstance(item, str) for item in categories)
        or len(set(categories)) != len(categories)
        or not set(categories) <= _SUPPORTED_GRANTS
        or not _REQUIRED_TEXT_GRANTS <= set(categories)
    ):
        raise HeldOutRunnerError(
            "The active API Pool role lacks required text grants."
        )

    endpoint = generation_endpoint(route["base_url"], route["protocol"])
    try:
        parsed = urlsplit(endpoint)
        hostname = parsed.hostname
        is_loopback = (
            hostname is not None
            and (
                hostname.casefold().rstrip(".") == "localhost"
                or ipaddress.ip_address(hostname).is_loopback
            )
        )
    except ValueError:
        is_loopback = False
    if (
        parsed.scheme == "http"
        and not is_loopback
        and route.get("allow_insecure_http") is not True
    ):
        raise HeldOutRunnerError(
            "The active API Pool route does not authorize insecure HTTP."
        )

    record = {
        "provider_id": route["provider_id"],
        "endpoint": endpoint,
        "protocol": route["protocol"],
        "model": route["model"],
        "profile_sha256": profile_sha256,
        "grant_categories": sorted(categories),
    }
    return {
        "record": record,
        "base_url": route["base_url"],
        "key_env": route["key_env"],
    }


def _assert_route_matches(expected_route, runtime_route, label):
    if expected_route != runtime_route["record"]:
        raise HeldOutRunnerError(
            f"The held-out {label} route differs from the active API Pool role."
        )


def _assert_stage_binding(config, name, route, prompt_sha256, label):
    stage = config["stages"][name]
    if stage["prompt_sha256"] != prompt_sha256:
        raise HeldOutRunnerError(
            f"The held-out {label} prompt binding differs from the frozen config."
        )
    _assert_route_matches(stage["route"], route, label)
    return stage


def _load_runner_config(evaluation_config):
    try:
        return _validate_config(evaluation_config)
    except HeldOutEvaluationError as exc:
        raise HeldOutRunnerError(
            "The held-out evaluation config is invalid."
        ) from exc


def build_frozen_evaluation_config(
    sample_plan,
    qualification_rules,
    *,
    config_id="api-l2-route-config",
    parameters=None,
):
    """Build and strictly validate a route-bound API L2 config without sending."""
    if parameters is None:
        parameters = dict(_DEFAULT_EVALUATION_PARAMETERS)
    if not isinstance(config_id, str) or not _CASE_ID.fullmatch(config_id):
        raise HeldOutRunnerError("The held-out evaluation config ID is invalid.")
    if not isinstance(parameters, dict):
        raise HeldOutRunnerError(
            "The held-out evaluation config parameters are invalid."
        )

    reviewer_route = resolve_runtime_api_route("FINAL_REVIEW_MODEL")
    generation_route = resolve_runtime_api_route("INITIAL_MODEL")
    if generation_route["record"] == reviewer_route["record"]:
        raise HeldOutRunnerError(
            "The held-out generator and reviewer must use distinct routes."
        )

    generation_record = dict(generation_route["record"])
    reviewer_record = dict(reviewer_route["record"])
    config = {
        "schema": EVALUATION_CONFIG_SCHEMA,
        "config_id": config_id,
        "route": reviewer_record,
        "policy_sha256": REVIEW_POLICY_SHA256,
        "taxonomy_sha256": TAXONOMY_SHA256,
        "reviewer_prompt_sha256": REVIEWER_PROMPT_SHA256,
        "parameters": dict(parameters),
        "stages": {
            "generation": {
                "route": generation_record,
                "prompt_sha256": _GENERATION_PROMPT_SHA256,
                "request_schema": _GENERATION_REQUEST_SCHEMA,
                "result_schema": _GENERATED_UNIT_RESULT_SCHEMA,
                "parameters": dict(parameters),
            },
            "independence_audit": {
                "route": generation_record,
                "prompt_sha256": _INDEPENDENCE_AUDIT_PROMPT_SHA256,
                "request_schema": _INDEPENDENCE_AUDIT_REQUEST_SCHEMA,
                "result_schema": (
                    "translatorai.api-l2-held-out-independence-audit-result.v2"
                ),
                "parameters": dict(parameters),
            },
            "adjudication": {
                "route": generation_record,
                "prompt_sha256": _ADJUDICATOR_PROMPT_SHA256,
                "request_schema": HELD_OUT_ADJUDICATION_REQUEST_SCHEMA,
                "result_schema": HELD_OUT_ADJUDICATION_RESULT_SCHEMA,
                "parameters": dict(parameters),
            },
            "reviewer": {
                "route": reviewer_record,
                "prompt_sha256": REVIEWER_PROMPT_SHA256,
                "request_schema": HELD_OUT_REVIEW_REQUEST_SCHEMA,
                "result_schema": HELD_OUT_REVIEW_RESULT_SCHEMA,
                "parameters": dict(parameters),
            },
        },
        "sample_plan": sample_plan,
        "qualification_rules": qualification_rules,
    }
    try:
        normalized, _, _ = _validate_config(config)
    except HeldOutEvaluationError as exc:
        raise HeldOutRunnerError(
            "The held-out evaluation config is invalid."
        ) from exc
    return normalized


def _validate_timeout(timeout):
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(timeout)
        or timeout <= 0
        or timeout > 600
    ):
        raise HeldOutRunnerError("The held-out API timeout is invalid.")
    return float(timeout)


def _generation_parameters(config, stage_name="reviewer"):
    parameters = config["stages"][stage_name]["parameters"]
    if set(parameters) - {"temperature", "top_p", "max_output_tokens"}:
        raise HeldOutRunnerError(
            "The held-out API generation parameters are unsupported."
        )
    normalized = {}
    for name, minimum, maximum in (
        ("temperature", 0, 2),
        ("top_p", 0, 1),
    ):
        value = parameters.get(name)
        if value is not None:
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not minimum <= value <= maximum
            ):
                raise HeldOutRunnerError(
                    "The held-out API generation parameters are invalid."
                )
            normalized[name] = value
    output_tokens = parameters.get("max_output_tokens")
    if (
        isinstance(output_tokens, bool)
        or not isinstance(output_tokens, int)
        or not 1 <= output_tokens <= 32768
    ):
        raise HeldOutRunnerError(
            "The held-out API output token limit is invalid."
        )
    normalized["max_tokens"] = output_tokens
    return normalized


def _verdict_object_schema(names):
    return {
        "type": "object",
        "properties": {
            name: {"type": "string", "enum": sorted(VERDICTS)}
            for name in names
        },
        "required": list(names),
        "additionalProperties": False,
    }


def _finding_schema(allowed_anchors=None):
    anchor_schema = {"type": "string"}
    if allowed_anchors is not None:
        anchor_schema["enum"] = sorted(allowed_anchors)
    return {
        "type": "object",
        "properties": {
            "code": {
                "type": "string",
                "enum": sorted(FINDING_TARGETS),
            },
            "severity": {
                "type": "string",
                "enum": sorted(SEVERITIES),
            },
            "anchor": anchor_schema,
        },
        "required": ["code", "severity", "anchor"],
        "additionalProperties": False,
    }


def _reviewer_result_schema():
    properties = {
        "schema": {"type": "string", "const": HELD_OUT_REVIEW_RESULT_SCHEMA},
        "case_id": {"type": "string"},
        "case_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        "request_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        "evaluation_config_sha256": {
            "type": "string",
            "pattern": "^[0-9a-f]{64}$",
        },
        "route_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        "policy_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        "taxonomy_id": {"type": "string", "const": TAXONOMY_ID},
        "taxonomy_sha256": {
            "type": "string",
            "const": TAXONOMY_SHA256,
        },
        "status": {"type": "string", "enum": ["reviewed", "abstain"]},
        "stage_verdicts": _verdict_object_schema(REVIEW_STAGES),
        "publication_checks": _verdict_object_schema(_REVIEW_CHECKS),
        "optimization_potential": {
            "type": "string",
            "enum": sorted(OPTIMIZATION_POTENTIALS),
        },
        "findings": {
            "type": "array",
            "items": _finding_schema(),
            "maxItems": 128,
        },
    }
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _adjudicated_case_schema(case):
    properties = {
        "id": {"type": "string", "const": case["id"]},
        "findings": {
            "type": "array",
            "items": _finding_schema(case["allowed_anchors"]),
            "maxItems": 128,
        },
        "stage_verdicts": _verdict_object_schema(REVIEW_STAGES),
        "publication_checks": _verdict_object_schema(_REVIEW_CHECKS),
        "adjudication_note": {"type": "string"},
    }
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _adjudicator_result_schema(request):
    unit_id = request["unit"]["id"]
    properties = {
        "schema": {
            "type": "string",
            "const": HELD_OUT_ADJUDICATION_RESULT_SCHEMA,
        },
        "unit_id": {"type": "string", "const": unit_id},
        "request_sha256": {
            "type": "string",
            "pattern": "^[0-9a-f]{64}$",
        },
        "independent": {"type": "boolean", "const": True},
        "basis": {"type": "string"},
        "cases": {
            "type": "array",
            "items": {
                "anyOf": [
                    _adjudicated_case_schema(case)
                    for case in request["unit"]["cases"]
                ],
            },
        },
    }
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _messages_for(value):
    return [
        {
            "role": "user",
            "content": json.dumps(
                value,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ),
        }
    ]


def _wire_body(route, messages, parameters, response_schema):
    payload = build_generation_request(
        route["record"]["protocol"],
        model=route["record"]["model"],
        messages=messages,
        temperature=parameters.get("temperature"),
        top_p=parameters.get("top_p"),
        max_tokens=parameters["max_tokens"],
        response_format={"type": "json_object"},
        response_schema=response_schema,
    )
    endpoint = generation_endpoint(
        route["base_url"],
        route["record"]["protocol"],
    )
    body = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    if endpoint != route["record"]["endpoint"]:
        raise HeldOutRunnerError("The held-out endpoint binding changed.")
    return endpoint, body


def _new_client(route, operation, timeout):
    api_key = get_runtime_pool_api_key(route["key_env"])
    if not isinstance(api_key, str) or not api_key:
        raise HeldOutRunnerError(
            "The configured API Pool credential is unavailable."
        )
    try:
        return ApiProtocolClient(
            base_url=route["base_url"],
            api_key=api_key,
            protocol=route["record"]["protocol"],
            timeout=timeout,
            max_retries=0,
            allow_chat_protocol=True,
            operation=operation,
        )
    except (TypeError, ValueError):
        raise HeldOutRunnerError(
            "The configured API Pool protocol cannot run held-out evaluation."
        ) from None


def _issue_evaluation_permit(
    *,
    packet,
    config_sha256,
    policy_sha256,
    route,
    operation,
    scope_id,
    body,
    intent_ledger,
):
    packet_sha256 = canonical_sha256(packet)
    stage = {
        _REVIEW_OPERATION: "api_l2_review",
        _ADJUDICATION_OPERATION: "api_l2_adjudication",
        _INDEPENDENCE_AUDIT_OPERATION: "api_l2_independence_audit",
        _GENERATION_OPERATION: "api_l2_generation",
    }[operation]
    intent_id = logical_api_call_intent_id(
        run_id=packet["packet_id"],
        scope_type="evaluation_case",
        scope_id=scope_id,
        stage=stage,
        attempt=1,
    )
    binding = OutboundPermitBinding(
        intent_id=intent_id,
        run_id=packet["packet_id"],
        bundle_sha256=packet_sha256,
        approval_sha256=config_sha256,
        policy_sha256=policy_sha256,
        profile_sha256=route["record"]["profile_sha256"],
        provider_id=route["record"]["provider_id"],
        endpoint=route["record"]["endpoint"],
        protocol=route["record"]["protocol"],
        model=route["record"]["model"],
        grant_categories=tuple(route["record"]["grant_categories"]),
        operation=operation,
        payload_sha256=hashlib.sha256(body).hexdigest(),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )
    permit = issue_api_outbound_permit(
        binding,
        intent_ledger=intent_ledger,
    )
    return permit, binding


async def _send_json(
    *,
    packet,
    config_sha256,
    policy_sha256,
    route,
    operation,
    scope_id,
    messages,
    response_schema,
    parameters,
    intent_ledger,
    timeout,
    label,
):
    endpoint, body = _wire_body(
        route,
        messages,
        parameters,
        response_schema,
    )
    client = _new_client(route, operation, timeout)
    permit, binding = _issue_evaluation_permit(
        packet=packet,
        config_sha256=config_sha256,
        policy_sha256=policy_sha256,
        route=route,
        operation=operation,
        scope_id=scope_id,
        body=body,
        intent_ledger=intent_ledger,
    )
    with bind_logical_api_call_intent(binding.intent_id):
        with bind_api_outbound_permit(permit, binding):
            response = await client.chat.completions.create(
                model=route["record"]["model"],
                messages=messages,
                temperature=parameters.get("temperature"),
                top_p=parameters.get("top_p"),
                max_tokens=parameters["max_tokens"],
                response_format={"type": "json_object"},
                response_schema=response_schema,
            )
    try:
        content = response.choices[0].message.content
    except (AttributeError, IndexError, KeyError, TypeError):
        raise HeldOutRunnerError(f"{label} response is invalid.") from None
    return _strict_object_json(content, label)


def _absolute_output_path(path, label):
    target = Path(path)
    if not target.is_absolute():
        raise HeldOutRunnerError(f"{label} path must be absolute.")
    if target.is_symlink() or (
        callable(getattr(target, "is_junction", None)) and target.is_junction()
    ):
        raise HeldOutRunnerError(f"{label} path cannot be a link.")
    if not target.parent.is_dir():
        raise HeldOutRunnerError(f"{label} parent directory is unavailable.")
    return target


def _case_output_directory(target, suffix):
    directory = target.with_name(target.name + suffix)
    if directory.exists():
        if directory.is_symlink() or (
            callable(getattr(directory, "is_junction", None))
            and directory.is_junction()
        ):
            raise HeldOutRunnerError("Held-out result directory cannot be a link.")
        if not directory.is_dir():
            raise HeldOutRunnerError("Held-out result directory is invalid.")
    else:
        try:
            directory.mkdir()
        except FileExistsError:
            if not directory.is_dir() or directory.is_symlink():
                raise HeldOutRunnerError(
                    "Held-out result directory is invalid."
                ) from None
    return directory


def _sidecar_path(directory, identifier):
    name = hashlib.sha256(identifier.encode("utf-8")).hexdigest() + ".json"
    return directory / name


def _load_existing_results(path, packet, config):
    rows = _read_json(path, "Held-out API reviewer results")
    try:
        normalized = _validated_results(packet, config, rows)
    except HeldOutEvaluationError:
        raise HeldOutRunnerError(
            "Saved held-out API reviewer results are invalid."
        ) from None
    if normalized.keys() != validate_held_out_packet(packet).keys():
        raise HeldOutRunnerError(
            "Saved held-out API reviewer results are incomplete."
        )
    return [normalized[case_id] for case_id in sorted(normalized)]


def _store_final_results(path, rows, packet, config):
    try:
        _create_exclusive_json(
            path,
            rows,
            "Held-out API reviewer results",
        )
    except HeldOutEvaluationError:
        if not path.is_file():
            raise
        existing = _load_existing_results(path, packet, config)
        if existing != rows:
            raise HeldOutRunnerError(
                "Saved held-out API reviewer results differ from case records."
            ) from None


def _validate_generation_specs(packet_id, unit_specs, sample_plan=None):
    if (
        not isinstance(packet_id, str)
        or not _CASE_ID.fullmatch(packet_id)
        or not isinstance(unit_specs, list)
        or not unit_specs
        or len(unit_specs) > 1000
    ):
        raise HeldOutRunnerError("Held-out generation plan is invalid.")
    normalized = []
    seen_units = set()
    seen_cases = set()
    seen_normalized_premises = set()
    for spec in unit_specs:
        if (
            not isinstance(spec, dict)
            or set(spec) - {
                "unit_id",
                "premise",
                "case_ids",
                "case_targets",
            }
            or not {"unit_id", "premise", "case_ids"} <= set(spec)
            or not isinstance(spec.get("unit_id"), str)
            or not _CASE_ID.fullmatch(spec["unit_id"])
            or spec["unit_id"] in seen_units
            or not isinstance(spec.get("premise"), str)
            or not spec["premise"].strip()
            or len(spec["premise"]) > 2048
            or not isinstance(spec.get("case_ids"), list)
            or not spec["case_ids"]
            or len(spec["case_ids"]) > 100
        ):
            raise HeldOutRunnerError("Held-out generation unit is invalid.")
        normalized_premise = _normalized_story_premise(spec["premise"])
        if normalized_premise in seen_normalized_premises:
            raise HeldOutRunnerError(
                "Held-out generation plan repeats a normalized story premise."
            )
        seen_normalized_premises.add(normalized_premise)
        seen_units.add(spec["unit_id"])
        case_ids = []
        for case_id in spec["case_ids"]:
            if (
                not isinstance(case_id, str)
                or not _CASE_ID.fullmatch(case_id)
                or case_id in seen_cases
            ):
                raise HeldOutRunnerError(
                    "Held-out generation case IDs are invalid."
                )
            seen_cases.add(case_id)
            case_ids.append(case_id)
        raw_targets = spec.get("case_targets")
        if raw_targets is None:
            raw_targets = [
                {"case_id": case_id, "findings": []}
                for case_id in case_ids
            ]
        if (
            not isinstance(raw_targets, list)
            or len(raw_targets) != len(case_ids)
        ):
            raise HeldOutRunnerError(
                "Held-out generation case targets are invalid."
            )
        targets_by_case = {}
        for target in raw_targets:
            if (
                not isinstance(target, dict)
                or set(target) != {"case_id", "findings"}
                or not isinstance(target.get("case_id"), str)
                or target.get("case_id") not in case_ids
                or target["case_id"] in targets_by_case
                or not isinstance(target.get("findings"), list)
            ):
                raise HeldOutRunnerError(
                    "Held-out generation case target is invalid."
                )
            findings = []
            for finding in target["findings"]:
                if (
                    not isinstance(finding, dict)
                    or set(finding) != {"code", "severity"}
                    or not isinstance(finding.get("code"), str)
                    or finding.get("code") not in FINDING_TARGETS
                    or not isinstance(finding.get("severity"), str)
                    or finding.get("severity") not in SEVERITY_GUIDANCE
                ):
                    raise HeldOutRunnerError(
                        "Held-out generation finding target is invalid."
                    )
                findings.append(
                    {
                        "code": finding["code"],
                        "definition": FINDING_TARGETS[finding["code"]][
                            "definition"
                        ],
                        "severity": finding["severity"],
                        "severity_guidance": SEVERITY_GUIDANCE[
                            finding["severity"]
                        ],
                    }
                )
            targets_by_case[target["case_id"]] = {
                "case_id": target["case_id"],
                "findings": findings,
            }
        normalized.append(
            {
                "unit_id": spec["unit_id"],
                "premise": spec["premise"].strip(),
                "case_ids": sorted(case_ids),
                "case_targets": [
                    targets_by_case[case_id]
                    for case_id in sorted(case_ids)
                ],
            }
        )
    normalized = sorted(normalized, key=lambda item: item["unit_id"])
    if sample_plan is not None:
        minimum_units = sample_plan["min_independent_units"]
        minimum_codes = sample_plan["min_independent_units_by_finding_code"]
        severity_units = {severity: set() for severity in SEVERITY_GUIDANCE}
        code_units = {code: set() for code in FINDING_TARGETS}
        clean_units = set()
        for spec in normalized:
            unit_id = spec["unit_id"]
            unit_findings = [
                finding
                for target in spec["case_targets"]
                for finding in target["findings"]
            ]
            if not unit_findings:
                clean_units.add(unit_id)
            for finding in unit_findings:
                severity_units[finding["severity"]].add(unit_id)
                code_units[finding["code"]].add(unit_id)
        if (
            any(
                len(severity_units[severity]) < minimum_units[severity]
                for severity in SEVERITY_GUIDANCE
            )
            or len(clean_units) < minimum_units["clean"]
            or any(
                len(code_units[code]) < minimum_codes[code]
                for code in FINDING_TARGETS
            )
        ):
            raise HeldOutRunnerError(
                "Held-out generation plan does not meet configured sample minima."
            )
    return normalized


def _generation_result_schema(spec):
    context_schema = {
        "type": "object",
        "properties": {
            field_name: {
                "type": "array",
                "items": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 2048,
                },
                "maxItems": 32,
            }
            for field_name in sorted(_REVIEW_CONTEXT_FIELDS)
        },
        "required": sorted(_REVIEW_CONTEXT_FIELDS),
        "additionalProperties": False,
    }
    text_schema = {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "paragraphs": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": 1,
            },
        },
        "required": ["title", "paragraphs"],
        "additionalProperties": False,
    }
    case_schema = {
        "type": "object",
        "properties": {
            "id": {"type": "string", "enum": spec["case_ids"]},
            "source": text_schema,
            "candidate": text_schema,
            "context": context_schema,
        },
        "required": ["id", "source", "candidate", "context"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {
            "schema": {"type": "string", "enum": [_GENERATED_UNIT_RESULT_SCHEMA]},
            "unit_id": {"type": "string", "enum": [spec["unit_id"]]},
            "request_sha256": {
                "type": "string",
                "pattern": "^[0-9a-f]{64}$",
            },
            "cases": {
                "type": "array",
                "items": case_schema,
                "minItems": len(spec["case_ids"]),
                "maxItems": len(spec["case_ids"]),
            },
        },
        "required": ["schema", "unit_id", "request_sha256", "cases"],
        "additionalProperties": False,
    }


def _generation_request(packet_id, spec, route, config_sha256, parameters):
    request = {
        "schema": "translatorai.api-l2-held-out-generation-request.v3",
        "kind": "generate_unit",
        "packet_id": packet_id,
        "unit_id": spec["unit_id"],
        "premise": spec["premise"],
        "case_ids": spec["case_ids"],
        "case_targets": spec["case_targets"],
        "taxonomy_id": TAXONOMY_ID,
        "taxonomy_sha256": TAXONOMY_SHA256,
        "generator_prompt_sha256": _GENERATION_PROMPT_SHA256,
        "generator_config_sha256": config_sha256,
        "generator_route_sha256": canonical_sha256(route["record"]),
        "parameters": parameters,
        "task": _GENERATION_TASK,
        "result_schema": _generation_result_schema(spec),
    }
    request["request_sha256"] = canonical_sha256(request)
    return request


def _normalize_generated_unit(value, request):
    if (
        not isinstance(value, dict)
        or set(value) != {
            "schema",
            "unit_id",
            "request_sha256",
            "cases",
        }
        or value.get("schema") != _GENERATED_UNIT_RESULT_SCHEMA
        or value.get("unit_id") != request["unit_id"]
        or value.get("request_sha256") != request["request_sha256"]
        or not isinstance(value.get("cases"), list)
        or len(value["cases"]) != len(request["case_ids"])
    ):
        raise HeldOutRunnerError("Held-out API generated unit is invalid.")
    cases = {}
    targets_by_case = {
        target["case_id"]: target["findings"]
        for target in request["case_targets"]
    }
    for row in value["cases"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"id", "source", "candidate", "context"}
            or not isinstance(row.get("id"), str)
            or row["id"] in cases
            or not _valid_text_object(row.get("source"))
            or not _valid_text_object(row.get("candidate"))
        ):
            raise HeldOutRunnerError(
                "Held-out API generated case is invalid."
            )
        try:
            context = _validate_review_context(row.get("context"))
        except HeldOutEvaluationError:
            raise HeldOutRunnerError(
                "Held-out API generated case context is invalid."
            ) from None
        required_context = {
            _TARGET_CONTEXT_FIELDS[finding["code"]]
            for finding in targets_by_case[row["id"]]
            if finding["code"] in _TARGET_CONTEXT_FIELDS
        }
        if any(not context[field_name] for field_name in required_context):
            raise HeldOutRunnerError(
                "Held-out generated case is missing required review context."
            )
        cases[row["id"]] = {
            "id": row["id"],
            "source": row["source"],
            "candidate": row["candidate"],
            "context": context,
        }
    if cases.keys() != set(request["case_ids"]):
        raise HeldOutRunnerError(
            "Held-out API generated unit coverage is incomplete."
        )
    return {
        "schema": _GENERATED_UNIT_RESULT_SCHEMA,
        "unit_id": request["unit_id"],
        "request_sha256": request["request_sha256"],
        "cases": [cases[case_id] for case_id in request["case_ids"]],
    }


def _assemble_generated_packet(
    packet_id,
    specs,
    route,
    generation_config_sha256,
    generated_units,
):
    cases = [
        {
            **case,
            "unit_id": unit["unit_id"],
        }
        for unit in generated_units
        for case in unit["cases"]
    ]
    manifest_units = []
    for spec, unit in zip(specs, generated_units, strict=True):
        manifest_units.append(
            {
                "unit_id": spec["unit_id"],
                "premise": spec["premise"],
                "generation_request_sha256": unit["request_sha256"],
                "case_ids": spec["case_ids"],
                "generated_content_sha256": canonical_sha256(
                    [
                        {
                            "id": case["id"],
                            "source": case["source"],
                            "candidate": case["candidate"],
                            "context": case["context"],
                        }
                        for case in sorted(
                            unit["cases"],
                            key=lambda item: item["id"],
                        )
                    ]
                ),
            }
        )
    packet = {
        "schema": HELD_OUT_PACKET_SCHEMA,
        "packet_id": packet_id,
        "split": "held_out",
        "unit_definition": "independent_story_premise_cluster_v1",
        "generation_manifest": {
            "schema": HELD_OUT_GENERATION_MANIFEST_SCHEMA,
            "generator_route": route["record"],
            "generator_route_sha256": canonical_sha256(route["record"]),
            "generator_prompt_sha256": _GENERATION_PROMPT_SHA256,
            "generator_config_sha256": generation_config_sha256,
            "units": manifest_units,
        },
        "cases": sorted(cases, key=lambda item: item["id"]),
    }
    try:
        validate_held_out_packet(packet)
    except HeldOutEvaluationError:
        raise HeldOutRunnerError(
            "The API-generated held-out packet failed strict validation."
        ) from None
    return packet


async def generate_held_out_api_packet(
    packet_id,
    unit_specs,
    evaluation_config,
    packet_path,
    *,
    intent_ledger,
    timeout,
    role="INITIAL_MODEL",
    qualification=False,
):
    """Generate held-out source/candidate units through a granted API Pool route."""
    if not isinstance(qualification, bool):
        raise HeldOutRunnerError("Held-out qualification mode is invalid.")
    config, config_sha256, _ = _load_runner_config(evaluation_config)
    specs = _validate_generation_specs(
        packet_id,
        unit_specs,
        config["sample_plan"] if qualification else None,
    )
    reviewer_route = resolve_runtime_api_route("FINAL_REVIEW_MODEL")
    _assert_stage_binding(
        config,
        "reviewer",
        reviewer_route,
        REVIEWER_PROMPT_SHA256,
        "reviewer",
    )
    route = resolve_runtime_api_route(role)
    if route["record"] == reviewer_route["record"]:
        raise HeldOutRunnerError(
            "The held-out generator must use a route distinct from the reviewer."
        )
    _assert_stage_binding(
        config,
        "generation",
        route,
        _GENERATION_PROMPT_SHA256,
        "generator",
    )
    parameters = _generation_parameters(config, "generation")
    timeout = _validate_timeout(timeout)
    target = _absolute_output_path(packet_path, "Held-out packet")
    directory = _case_output_directory(target, ".generated-units")
    generation_config_sha256 = canonical_sha256(
        {
            "evaluation_config_sha256": config_sha256,
            "policy_sha256": config["policy_sha256"],
            "prompt_sha256": _GENERATION_PROMPT_SHA256,
            "route_sha256": canonical_sha256(route["record"]),
            "parameters": parameters,
        }
    )
    requests = [
        _generation_request(
            packet_id,
            spec,
            route,
            generation_config_sha256,
            parameters,
        )
        for spec in specs
    ]
    if target.exists():
        packet = _read_json(target, "Held-out API-generated packet")
        try:
            validate_held_out_packet(packet)
        except HeldOutEvaluationError:
            raise HeldOutRunnerError(
                "Saved API-generated held-out packet is invalid."
            ) from None
        manifest = packet["generation_manifest"]
        if (
            packet["packet_id"] != packet_id
            or manifest["generator_route"] != route["record"]
            or manifest["generator_config_sha256"]
            != generation_config_sha256
            or [
                {
                    "unit_id": row["unit_id"],
                    "premise": row["premise"],
                    "case_ids": row["case_ids"],
                    "generation_request_sha256": row[
                        "generation_request_sha256"
                    ],
                }
                for row in manifest["units"]
            ]
            != [
                {
                    "unit_id": spec["unit_id"],
                    "premise": spec["premise"],
                    "case_ids": spec["case_ids"],
                    "generation_request_sha256": request["request_sha256"],
                }
                for spec, request in zip(specs, requests, strict=True)
            ]
        ):
            raise HeldOutRunnerError(
                "Saved API-generated packet differs from the active plan."
            )
        return packet

    generated_units = []
    packet_binding = {"packet_id": packet_id, "generation_plan": specs}
    for spec, request in zip(specs, requests, strict=True):
        unit_path = _sidecar_path(directory, spec["unit_id"])
        if unit_path.exists():
            saved = _read_json(
                unit_path,
                "Held-out API-generated unit",
            )
            generated_units.append(
                _normalize_generated_unit(saved, request)
            )
            continue
        request_config_sha256 = canonical_sha256(
            {
                "generation_config_sha256": generation_config_sha256,
                "request_sha256": request["request_sha256"],
            }
        )
        value = await _send_json(
            packet=packet_binding,
            config_sha256=request_config_sha256,
            policy_sha256=config["policy_sha256"],
            route=route,
            operation=_GENERATION_OPERATION,
            scope_id=spec["unit_id"],
            messages=_messages_for(request),
            response_schema=request["result_schema"],
            parameters=parameters,
            intent_ledger=intent_ledger,
            timeout=timeout,
            label="Held-out API generation",
        )
        normalized = _normalize_generated_unit(value, request)
        _create_exclusive_json(
            unit_path,
            normalized,
            "Held-out API-generated unit",
        )
        generated_units.append(normalized)

    packet = _assemble_generated_packet(
        packet_id,
        specs,
        route,
        generation_config_sha256,
        generated_units,
    )
    _create_exclusive_json(
        target,
        packet,
        "Held-out API-generated packet",
    )
    return packet


async def run_held_out_api_reviewer(
    packet,
    evaluation_config,
    results_path,
    *,
    intent_ledger,
    timeout,
    role="FINAL_REVIEW_MODEL",
):
    """Call the bound API Pool reviewer once per held-out case and recover safely."""
    packet_cases = validate_held_out_packet(packet)
    config, config_sha256, _ = _load_runner_config(evaluation_config)
    route = resolve_runtime_api_route(role)
    _assert_stage_binding(
        config,
        "reviewer",
        route,
        REVIEWER_PROMPT_SHA256,
        "reviewer",
    )
    parameters = _generation_parameters(config, "reviewer")
    timeout = _validate_timeout(timeout)
    target = _absolute_output_path(
        results_path,
        "Held-out reviewer results",
    )
    case_directory = _case_output_directory(target, ".cases")
    if target.exists():
        return _load_existing_results(target, packet, config)

    requests = {
        row["case_id"]: row
        for row in build_held_out_reviewer_requests(packet, config)
    }
    results = {}
    for case_id in sorted(packet_cases):
        case_path = _sidecar_path(case_directory, case_id)
        if case_path.exists():
            row = _read_json(case_path, "Held-out API reviewer case result")
            try:
                results[case_id] = _validated_results(
                    packet,
                    config,
                    [row],
                )[case_id]
            except (HeldOutEvaluationError, KeyError):
                raise HeldOutRunnerError(
                    "Saved held-out API reviewer case result is invalid."
                ) from None
            continue
        request = requests[case_id]
        row = await _send_json(
            packet=packet,
            config_sha256=config_sha256,
            policy_sha256=config["policy_sha256"],
            route=route,
            operation=_REVIEW_OPERATION,
            scope_id=case_id,
            messages=_messages_for(request),
            response_schema=_reviewer_result_schema(),
            parameters=parameters,
            intent_ledger=intent_ledger,
            timeout=timeout,
            label="Held-out API reviewer",
        )
        try:
            normalized = _validated_results(
                packet,
                config,
                [row],
            )[case_id]
        except (HeldOutEvaluationError, KeyError):
            raise HeldOutRunnerError(
                "Held-out API reviewer result does not match its request."
            ) from None
        _create_exclusive_json(
            case_path,
            normalized,
            "Held-out API reviewer case result",
        )
        results[case_id] = normalized

    rows = [results[case_id] for case_id in sorted(results)]
    _store_final_results(target, rows, packet, config)
    return rows


def _adjudicator_config_sha256(
    evaluation_config_sha256,
    policy_sha256,
    route,
):
    return canonical_sha256(
        {
            "schema": HELD_OUT_ADJUDICATION_REQUEST_SCHEMA,
            "evaluation_config_sha256": evaluation_config_sha256,
            "policy_sha256": policy_sha256,
            "adjudicator_prompt_sha256": _ADJUDICATOR_PROMPT_SHA256,
            "adjudicator_route_sha256": canonical_sha256(route["record"]),
            "taxonomy_sha256": TAXONOMY_SHA256,
        }
    )


def _adjudicator_requests_sha256(requests):
    request_bindings = sorted(
        [
            {
                "unit_id": request["unit"]["id"],
                "request_sha256": request["request_sha256"],
            }
            for request in requests
        ],
        key=lambda row: row["unit_id"],
    )
    return canonical_sha256(request_bindings)


def _unit_requests(
    packet,
    packet_sha256,
    *,
    evaluation_config_sha256,
    policy_sha256,
    route,
    adjudication_config_sha256,
):
    cases = validate_held_out_packet(packet)
    grouped = {}
    for case_id, case in cases.items():
        grouped.setdefault(case["unit_id"], []).append(case_id)
    requests = []
    for unit_id in sorted(grouped):
        unit_cases = [
            {
                "id": case_id,
                "source": cases[case_id]["source"],
                "candidate": cases[case_id]["candidate"],
                "context": cases[case_id]["context"],
                "allowed_anchors": _allowed_finding_anchors(cases[case_id]),
            }
            for case_id in sorted(grouped[unit_id])
        ]
        request = {
            "schema": HELD_OUT_ADJUDICATION_REQUEST_SCHEMA,
            "split": "held_out",
            "packet_sha256": packet_sha256,
            "evaluation_config_sha256": evaluation_config_sha256,
            "policy_sha256": policy_sha256,
            "adjudicator_prompt_sha256": _ADJUDICATOR_PROMPT_SHA256,
            "adjudicator_config_sha256": adjudication_config_sha256,
            "adjudicator_route_sha256": canonical_sha256(route["record"]),
            "taxonomy_id": TAXONOMY_ID,
            "taxonomy_sha256": TAXONOMY_SHA256,
            "task": _ADJUDICATION_TASK,
            "taxonomy": {
                "finding_codes": FINDING_TARGETS,
                "severity_guidance": SEVERITY_GUIDANCE,
                "stages": list(REVIEW_STAGES),
                "publication_checks": list(_REVIEW_CHECKS),
                "verdicts": sorted(VERDICTS),
                "severities": sorted(SEVERITIES),
            },
            "unit": {
                "id": unit_id,
                "cases": unit_cases,
            },
        }
        request["result_schema"] = _adjudicator_result_schema(request)
        request["request_sha256"] = canonical_sha256(request)
        requests.append(request)
    return cases, requests


def _validate_unit_result(value, request):
    unit_id = request["unit"]["id"]
    expected_case_ids = [
        case["id"] for case in request["unit"]["cases"]
    ]
    if (
        not isinstance(value, dict)
        or set(value)
        != {
            "schema",
            "unit_id",
            "request_sha256",
            "independent",
            "basis",
            "cases",
        }
        or value.get("schema") != HELD_OUT_ADJUDICATION_RESULT_SCHEMA
        or value.get("unit_id") != unit_id
        or value.get("request_sha256") != request["request_sha256"]
        or value.get("independent") is not True
        or not isinstance(value.get("basis"), str)
        or not value["basis"].strip()
        or len(value["basis"]) > 1024
        or not isinstance(value.get("cases"), list)
        or len(value["cases"]) != len(expected_case_ids)
    ):
        raise HeldOutRunnerError(
            "Held-out API adjudicator unit result is invalid."
        )
    rows = {}
    for row in value["cases"]:
        if (
            not isinstance(row, dict)
            or set(row) != _KEY_CASE_FIELDS
            or not isinstance(row.get("id"), str)
            or row["id"] in rows
        ):
            raise HeldOutRunnerError(
                "Held-out API adjudicator case result is invalid."
            )
        rows[row["id"]] = row
    if rows.keys() != set(expected_case_ids):
        raise HeldOutRunnerError(
            "Held-out API adjudicator case coverage is incomplete."
        )
    cases_by_id = {
        case["id"]: case for case in request["unit"]["cases"]
    }
    for case_id, row in rows.items():
        case = cases_by_id[case_id]
        if (
            not isinstance(row.get("findings"), list)
            or len(row["findings"]) > 128
            or not isinstance(row.get("adjudication_note"), str)
            or not row["adjudication_note"].strip()
            or len(row["adjudication_note"]) > 4096
        ):
            raise HeldOutRunnerError(
                "Held-out API adjudicator case result is invalid."
            )
        for finding in row["findings"]:
            if (
                not isinstance(finding, dict)
                or set(finding) != {"code", "severity", "anchor"}
                or not isinstance(finding.get("code"), str)
                or finding.get("code") not in FINDING_TARGETS
                or not isinstance(finding.get("severity"), str)
                or finding.get("severity") not in SEVERITIES
            ):
                raise HeldOutRunnerError(
                    "Held-out API adjudicator finding is invalid."
                )
            try:
                _validate_anchor(finding["anchor"], case)
            except (ValueError, KeyError, TypeError):
                raise HeldOutRunnerError(
                    "Held-out API adjudicator finding anchor is invalid."
                ) from None
    return {
        "schema": HELD_OUT_ADJUDICATION_RESULT_SCHEMA,
        "unit_id": unit_id,
        "request_sha256": request["request_sha256"],
        "independent": True,
        "basis": value["basis"],
        "cases": [rows[case_id] for case_id in expected_case_ids],
    }


def _allowed_finding_anchors(case):
    return [
        anchor
        for side in ("candidate", "source")
        for anchor in (
            [f"{side}.title"]
            + [
                f"{side}.paragraphs.{index}"
                for index in range(len(case[side]["paragraphs"]))
            ]
        )
    ]


def _build_adjudicated_key(
    packet,
    route,
    unit_rows,
    independence_audit,
    adjudication_config_sha256,
    adjudication_requests_sha256,
):
    packet_sha256 = canonical_sha256(packet)
    key = {
        "schema": HELD_OUT_KEY_SCHEMA,
        "key_id": f"held-out-key-{packet_sha256[:20]}",
        "split": "held_out",
        "notice": (
            "API-adjudicated without reviewer results in the adjudicator "
            "requests; independent storage and OS isolation are not attested."
        ),
        "taxonomy_id": TAXONOMY_ID,
        "taxonomy_sha256": TAXONOMY_SHA256,
        "packet_content_sha256": packet_sha256,
        "adjudicator_prompt_sha256": _ADJUDICATOR_PROMPT_SHA256,
        "adjudicator_requests_sha256": adjudication_requests_sha256,
        "adjudicator_config_sha256": adjudication_config_sha256,
        "adjudication_mode": "api_blind",
        "adjudicator_route": route["record"],
        "adjudicator_route_sha256": canonical_sha256(route["record"]),
        "blind_to_reviewer_results": True,
        "independence_audit": independence_audit,
        "unit_adjudications": [
            {
                "unit_id": row["unit_id"],
                "independent": row["independent"],
                "basis": row["basis"],
                "request_sha256": row["request_sha256"],
            }
            for row in unit_rows
        ],
        "cases": [
            case
            for unit_row in unit_rows
            for case in unit_row["cases"]
        ],
    }
    try:
        packet_cases = validate_held_out_packet(packet)
        _validate_key(key, packet_cases, packet_sha256)
    except HeldOutEvaluationError:
        raise HeldOutRunnerError(
            "The AI-adjudicated held-out key failed strict validation."
        ) from None
    return key


def _load_existing_key(
    path,
    packet,
    route,
    adjudication_config_sha256,
    adjudication_requests_sha256,
):
    key = _read_json(path, "Held-out API adjudicator key")
    try:
        _validate_key(
            key,
            validate_held_out_packet(packet),
            canonical_sha256(packet),
        )
    except HeldOutEvaluationError:
        raise HeldOutRunnerError(
            "Saved held-out API adjudicator key is invalid."
        ) from None
    if key["adjudicator_route"] != route["record"]:
        raise HeldOutRunnerError(
            "Saved held-out API adjudicator key has a different route."
        )
    if (
        key["adjudicator_prompt_sha256"] != _ADJUDICATOR_PROMPT_SHA256
        or key["adjudicator_config_sha256"] != adjudication_config_sha256
        or key["adjudicator_requests_sha256"]
        != adjudication_requests_sha256
    ):
        raise HeldOutRunnerError(
            "Saved held-out API adjudicator key has different request bindings."
        )
    return key


def _independence_audit_request(
    packet,
    packet_sha256,
    *,
    evaluation_config_sha256,
    policy_sha256,
    parameters,
):
    unit_ids = sorted(
        {case["unit_id"] for case in validate_held_out_packet(packet).values()}
    )
    result_schema = _independence_audit_result_schema(
        packet_sha256,
        unit_ids,
    )
    request = {
        "schema": (
            "translatorai.api-l2-held-out-independence-audit-request.v2"
        ),
        "kind": "independence_audit",
        "packet_sha256": packet_sha256,
        "prompt_sha256": _INDEPENDENCE_AUDIT_PROMPT_SHA256,
        "evaluation_config_sha256": evaluation_config_sha256,
        "policy_sha256": policy_sha256,
        "parameters": parameters,
        "task": _INDEPENDENCE_AUDIT_TASK,
        "unit_ids": unit_ids,
        "result_schema": result_schema,
        "packet": packet,
    }
    request["request_sha256"] = canonical_sha256(request)
    return request


def _independence_audit_result_schema(packet_sha256, unit_ids):
    return {
        "type": "object",
        "properties": {
            "schema": {
                "type": "string",
                "const": (
                    "translatorai.api-l2-held-out-independence-audit-result.v2"
                ),
            },
            "packet_sha256": {"type": "string", "const": packet_sha256},
            "request_sha256": {
                "type": "string",
                "pattern": "^[0-9a-f]{64}$",
            },
            "unit_ids": {
                "type": "array",
                "items": {"type": "string", "enum": unit_ids},
                "minItems": len(unit_ids),
                "maxItems": len(unit_ids),
                "uniqueItems": True,
            },
            "independent": {"type": "boolean"},
            "basis": {"type": "string"},
            "duplicate_groups": {
                "type": "array",
                "items": {
                    "type": "array",
                    "items": {"type": "string", "enum": unit_ids},
                    "minItems": 2,
                    "uniqueItems": True,
                },
            },
        },
        "required": [
            "schema",
            "packet_sha256",
            "request_sha256",
            "unit_ids",
            "independent",
            "basis",
            "duplicate_groups",
        ],
        "additionalProperties": False,
    }


def _independence_audit_config_sha256(request, route):
    return canonical_sha256(
        {
            "prompt_sha256": _INDEPENDENCE_AUDIT_PROMPT_SHA256,
            "route_sha256": canonical_sha256(route["record"]),
            "evaluation_config_sha256": request["evaluation_config_sha256"],
            "policy_sha256": request["policy_sha256"],
            "parameters": request["parameters"],
        }
    )


def _validate_independence_audit(value, request, route):
    expected = {
        "schema": HELD_OUT_INDEPENDENCE_AUDIT_SCHEMA,
        "packet_content_sha256": request["packet_sha256"],
        "request_sha256": request["request_sha256"],
        "audit_prompt_sha256": _INDEPENDENCE_AUDIT_PROMPT_SHA256,
        "audit_route": route["record"],
        "audit_route_sha256": canonical_sha256(route["record"]),
        "audit_config_sha256": _independence_audit_config_sha256(
            request,
            route,
        ),
        "unit_ids": request["unit_ids"],
        "blind_to_reviewer_results": True,
        "independent": True,
        "duplicate_groups": [],
    }
    if (
        not isinstance(value, dict)
        or value.get("schema")
        != "translatorai.api-l2-held-out-independence-audit-result.v2"
        or value.get("packet_sha256") != request["packet_sha256"]
        or value.get("request_sha256") != request["request_sha256"]
        or value.get("unit_ids") != request["unit_ids"]
        or value.get("independent") is not True
        or value.get("duplicate_groups") != []
        or not isinstance(value.get("basis"), str)
        or not value["basis"].strip()
        or len(value["basis"]) > 2048
    ):
        raise HeldOutRunnerError(
            "Held-out API independence audit result is invalid."
        )
    return {
        **expected,
        "basis": value["basis"],
    }


async def run_held_out_api_adjudication(
    packet,
    evaluation_config,
    key_path,
    *,
    intent_ledger,
    timeout,
    role="INITIAL_MODEL",
):
    """Ask a separate API Pool route to adjudicate units without reviewer output."""
    validate_held_out_packet(packet)
    config, config_sha256, _ = _load_runner_config(evaluation_config)
    reviewer_route = resolve_runtime_api_route("FINAL_REVIEW_MODEL")
    _assert_stage_binding(
        config,
        "reviewer",
        reviewer_route,
        REVIEWER_PROMPT_SHA256,
        "reviewer",
    )
    route = resolve_runtime_api_route(role)
    if route["record"] == reviewer_route["record"]:
        raise HeldOutRunnerError(
            "The API adjudicator must use a route distinct from the reviewer."
        )

    _assert_stage_binding(
        config,
        "adjudication",
        route,
        _ADJUDICATOR_PROMPT_SHA256,
        "adjudicator",
    )
    _assert_stage_binding(
        config,
        "independence_audit",
        route,
        _INDEPENDENCE_AUDIT_PROMPT_SHA256,
        "independence audit",
    )
    adjudication_parameters = _generation_parameters(
        config,
        "adjudication",
    )
    audit_parameters = _generation_parameters(
        config,
        "independence_audit",
    )
    timeout = _validate_timeout(timeout)
    target = _absolute_output_path(key_path, "Held-out adjudicator key")
    unit_directory = _case_output_directory(target, ".units")
    packet_sha256 = canonical_sha256(packet)
    adjudication_config_sha256 = _adjudicator_config_sha256(
        config_sha256,
        config["policy_sha256"],
        route,
    )
    packet_cases, requests = _unit_requests(
        packet,
        packet_sha256,
        evaluation_config_sha256=config_sha256,
        policy_sha256=config["policy_sha256"],
        route=route,
        adjudication_config_sha256=adjudication_config_sha256,
    )
    adjudication_requests_sha256 = _adjudicator_requests_sha256(requests)
    audit_request = _independence_audit_request(
        packet,
        packet_sha256,
        evaluation_config_sha256=config_sha256,
        policy_sha256=config["policy_sha256"],
        parameters=audit_parameters,
    )
    audit_directory = _case_output_directory(target, ".independence")
    audit_path = audit_directory / "audit.json"
    if target.exists():
        return _load_existing_key(
            target,
            packet,
            route,
            adjudication_config_sha256,
            adjudication_requests_sha256,
        )

    if audit_path.exists():
        independence_audit = _read_json(
            audit_path,
            "Held-out API independence audit",
        )
        try:
            expected_audit = _validate_independence_audit(
                {
                    "schema": "translatorai.api-l2-held-out-independence-audit-result.v2",
                    "packet_sha256": independence_audit.get(
                        "packet_content_sha256"
                    ),
                    "request_sha256": independence_audit.get("request_sha256"),
                    "unit_ids": independence_audit.get("unit_ids"),
                    "independent": independence_audit.get("independent"),
                    "duplicate_groups": independence_audit.get(
                        "duplicate_groups"
                    ),
                    "basis": independence_audit.get("basis"),
                },
                audit_request,
                route,
            )
        except (HeldOutRunnerError, AttributeError):
            raise HeldOutRunnerError(
                "Saved held-out API independence audit is invalid."
            ) from None
        if independence_audit != expected_audit:
            raise HeldOutRunnerError(
                "Saved held-out API independence audit has changed bindings."
            )
    else:
        audit_config_sha256 = _independence_audit_config_sha256(
            audit_request,
            route,
        )
        audit_value = await _send_json(
            packet=packet,
            config_sha256=audit_config_sha256,
            policy_sha256=config["policy_sha256"],
            route=route,
            operation=_INDEPENDENCE_AUDIT_OPERATION,
            scope_id=f"{packet['packet_id']}-whole-packet-audit",
            messages=_messages_for(audit_request),
            response_schema=audit_request["result_schema"],
            parameters=audit_parameters,
            intent_ledger=intent_ledger,
            timeout=timeout,
            label="Held-out API independence audit",
        )
        independence_audit = _validate_independence_audit(
            audit_value,
            audit_request,
            route,
        )
        _create_exclusive_json(
            audit_path,
            independence_audit,
            "Held-out API independence audit",
        )

    unit_rows = []
    for request in requests:
        unit_id = request["unit"]["id"]
        unit_path = _sidecar_path(unit_directory, unit_id)
        if unit_path.exists():
            saved = _read_json(unit_path, "Held-out API adjudicator unit result")
            unit_rows.append(_validate_unit_result(saved, request))
            continue

        request_config_sha256 = canonical_sha256(
            {
                "adjudicator_prompt_sha256": _ADJUDICATOR_PROMPT_SHA256,
                "adjudicator_config_sha256": adjudication_config_sha256,
                "request_sha256": request["request_sha256"],
            }
        )
        value = await _send_json(
            packet=packet,
            config_sha256=request_config_sha256,
            policy_sha256=config["policy_sha256"],
            route=route,
            operation=_ADJUDICATION_OPERATION,
            scope_id=unit_id,
            messages=_messages_for(request),
            response_schema=request["result_schema"],
            parameters=adjudication_parameters,
            intent_ledger=intent_ledger,
            timeout=timeout,
            label="Held-out API adjudicator",
        )
        normalized = _validate_unit_result(value, request)
        _create_exclusive_json(
            unit_path,
            normalized,
            "Held-out API adjudicator unit result",
        )
        unit_rows.append(normalized)

    key = _build_adjudicated_key(
        packet,
        route,
        unit_rows,
        independence_audit,
        adjudication_config_sha256,
        adjudication_requests_sha256,
    )
    if packet_cases.keys() != {
        row["id"] for row in key["cases"]
    }:
        raise HeldOutRunnerError(
            "The AI-adjudicated held-out key does not cover the packet."
        )
    try:
        _create_exclusive_json(
            target,
            key,
            "Held-out API adjudicator key",
        )
    except HeldOutEvaluationError:
        if not target.is_file():
            raise
        existing = _load_existing_key(
            target,
            packet,
            route,
            adjudication_config_sha256,
            adjudication_requests_sha256,
        )
        if existing != key:
            raise HeldOutRunnerError(
                "Saved held-out API adjudicator key differs from unit records."
            ) from None
        return existing
    return key
