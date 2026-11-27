"""Session-only OpenAI-compatible provider pool configuration."""

import json
import os
import re
from datetime import date

from api_protocols import (
    DEFAULT_GENERATION_PROTOCOL,
    SUPPORTED_GENERATION_PROTOCOLS,
)

POOL_ENV = "TRANSLATORAI_API_POOL"
FALLBACK_ENV = "TRANSLATORAI_POOL_FALLBACK"
MODEL_ORIGINS_ENV = "TRANSLATORAI_MODEL_ORIGINS"
_ID = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,63}\Z")
_ORIGIN_CLASSES = {"domestic", "overseas", "unknown"}
_ORIGIN_FIELDS = {
    "model_origin_class",
    "model_producer",
    "model_origin_evidence",
    "model_origin_verified_at",
}


def _reject_duplicate_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("API configuration contains duplicate JSON keys.")
        result[key] = value
    return result


def _load_json_object(raw, error_message):
    try:
        value = json.loads(raw, object_pairs_hook=_reject_duplicate_json_keys)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(error_message) from exc
    if not isinstance(value, dict):
        raise ValueError(error_message)
    return value


def _model_origin(entry):
    origin_class = entry.get("model_origin_class", "unknown")
    if not isinstance(origin_class, str) or origin_class not in _ORIGIN_CLASSES:
        raise ValueError("Invalid model origin class.")
    if origin_class == "unknown":
        if any(
            not isinstance(entry.get(field, ""), str) or entry.get(field, "") != ""
            for field in _ORIGIN_FIELDS - {"model_origin_class"}
        ):
            raise ValueError("Unknown model origin cannot include source evidence.")
        return origin_class
    producer = entry.get("model_producer")
    evidence = entry.get("model_origin_evidence")
    verified_at = entry.get("model_origin_verified_at")
    if (
        not isinstance(producer, str)
        or not producer.strip()
        or len(producer) > 128
        or not isinstance(evidence, str)
        or not evidence.strip()
        or len(evidence) > 1000
        or not isinstance(verified_at, str)
        or len(verified_at) != 10
    ):
        raise ValueError("Model origin evidence is incomplete.")
    try:
        parsed_date = date.fromisoformat(verified_at)
    except ValueError as exc:
        raise ValueError("Model origin date must use YYYY-MM-DD.") from exc
    if parsed_date.isoformat() != verified_at:
        raise ValueError("Model origin date must use YYYY-MM-DD.")
    return origin_class


def resolve_pool_route(alias: str) -> dict:
    slot = alias.removeprefix("pool:")
    if not alias.startswith("pool:") or not _ID.fullmatch(slot):
        raise ValueError("Invalid API pool slot.")
    pool = _load_json_object(
        os.environ.get(POOL_ENV, "{}"),
        "Invalid API pool configuration.",
    )
    if not isinstance(pool, dict) or not isinstance(pool.get(slot), dict):
        raise ValueError(f"API pool slot '{slot}' is not configured.")
    if any(
        name != slot and isinstance(name, str) and name.casefold() == slot.casefold()
        for name in pool
    ):
        raise ValueError("API pool identifiers must be unique ignoring case.")
    entry = pool[slot]
    url, model = entry.get("base_url"), entry.get("model")
    protocol = entry.get("protocol", DEFAULT_GENERATION_PROTOCOL)
    if not isinstance(url, str) or not url.strip():
        raise ValueError(f"API pool slot '{slot}' requires a URL.")
    if (
        not isinstance(model, str)
        or not model
        or model != model.strip()
        or len(model) > 256
        or any(
            ord(character) < 0x20 or ord(character) == 0x7F
            for character in model
        )
    ):
        raise ValueError(f"API pool slot '{slot}' requires a model ID.")
    if protocol not in SUPPORTED_GENERATION_PROTOCOLS:
        raise ValueError("API pool generation protocol is not supported.")
    allow_insecure_http = entry.get("allow_insecure_http", False)
    if not isinstance(allow_insecure_http, bool):
        raise ValueError("API pool HTTP transport authorization must be boolean.")
    route = {
        "provider_id": f"pool-{slot}",
        "base_url": url,
        "model": model,
        "protocol": protocol,
        "key_env": f"TRANSLATORAI_POOL_KEY_{slot.upper()}",
        "model_origin_class": _model_origin(entry),
    }
    if allow_insecure_http:
        route["allow_insecure_http"] = True
    return route


def model_origin_class_for_provider(
    provider_id: str | None,
    model_id: str | None = None,
) -> str:
    """Resolve explicit source metadata without inferring it from model or URL."""
    if isinstance(provider_id, str) and provider_id.startswith("pool-"):
        slot = provider_id[len("pool-"):]
        if not _ID.fullmatch(slot):
            raise ValueError("Invalid API pool provider ID.")
        route = resolve_pool_route(f"pool:{slot}")
        if (
            not isinstance(model_id, str)
            or model_id.casefold() != route["model"].casefold()
        ):
            return "unknown"
        return route["model_origin_class"]

    embedding = _load_json_object(
        os.environ.get("TRANSLATORAI_EMBEDDING_CONFIG", "{}"),
        "Invalid embedding configuration.",
    )
    if (
        isinstance(embedding, dict)
        and isinstance(provider_id, str)
        and provider_id.lower() == str(embedding.get("provider", "")).lower()
        and isinstance(model_id, str)
        and model_id.casefold() == str(embedding.get("model", "")).casefold()
    ):
        origin_fields = set(embedding) & _ORIGIN_FIELDS
        if origin_fields:
            if origin_fields != _ORIGIN_FIELDS:
                raise ValueError("Incomplete embedding model origin metadata.")
            return _model_origin(embedding)

    decision = _load_json_object(
        os.environ.get("TRANSLATORAI_DECISION_CONFIG", "{}"),
        "Invalid decision configuration.",
    )
    if (
        isinstance(decision, dict)
        and isinstance(provider_id, str)
        and provider_id.lower() == str(decision.get("provider", "")).lower()
        and isinstance(model_id, str)
        and model_id.casefold() == str(decision.get("model", "")).casefold()
    ):
        origin_fields = set(decision) & _ORIGIN_FIELDS
        if origin_fields:
            if origin_fields != _ORIGIN_FIELDS:
                raise ValueError("Incomplete decision model origin metadata.")
            return _model_origin(decision)

    if (
        not isinstance(provider_id, str)
        or not isinstance(model_id, str)
        or not model_id
        or model_id != model_id.strip()
        or len(model_id) > 256
        or any(
            ord(character) < 0x20 or ord(character) == 0x7F
            for character in model_id
        )
    ):
        return "unknown"

    origins = _load_json_object(
        os.environ.get(MODEL_ORIGINS_ENV, "{}"),
        "Invalid model origin registry.",
    )

    normalized = {}
    for provider_name, model_origins in origins.items():
        if not isinstance(provider_name, str) or not _ID.fullmatch(provider_name):
            raise ValueError("Invalid model origin registry provider ID.")
        folded_provider = provider_name.casefold()
        if folded_provider in normalized:
            raise ValueError(
                "Model origin registry provider IDs must be unique ignoring case."
            )
        if not isinstance(model_origins, dict):
            raise ValueError("Invalid model origin registry entry.")
        normalized_models = {}
        for model_name, origin in model_origins.items():
            if (
                not isinstance(model_name, str)
                or not model_name
                or model_name != model_name.strip()
                or len(model_name) > 256
                or any(
                    ord(character) < 0x20 or ord(character) == 0x7F
                    for character in model_name
                )
            ):
                raise ValueError("Invalid model origin registry model ID.")
            folded_model = model_name.casefold()
            if folded_model in normalized_models:
                raise ValueError(
                    "Model origin registry model IDs must be unique ignoring case."
                )
            if not isinstance(origin, dict) or set(origin) != _ORIGIN_FIELDS:
                raise ValueError("Invalid model origin registry entry.")
            normalized_models[folded_model] = _model_origin(origin)
        normalized[folded_provider] = normalized_models
    if not isinstance(provider_id, str):
        return "unknown"
    return normalized.get(provider_id.casefold(), {}).get(
        model_id.casefold(),
        "unknown",
    )
