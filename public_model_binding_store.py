"""Persist public model documentation bound to dedicated API routes."""

from copy import deepcopy
from datetime import datetime, timezone
import json
import re
from pathlib import Path

from model_capability_store import endpoint_fingerprint
from official_model_catalog import (
    _allowed_url,
    catalog_field_coverage_fields,
    catalog_unknown_field_coverage,
)
from utils import open_regular_file, write_text_atomically


_MAX_FILE_BYTES = 2 * 1024 * 1024
_MAX_RECORDS = 96
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}\Z")
_BINDING_FIELDS_V1 = {
    "route_id",
    "provider_id",
    "protocol",
    "endpoint_sha256",
    "request_model_id",
    "official_provider",
    "official_model_id",
    "match_basis",
    "model",
    "source",
    "saved_at",
}
_BINDING_FIELDS_V2 = _BINDING_FIELDS_V1 | {"source_documents"}
_BINDING_FIELDS_V3 = _BINDING_FIELDS_V2 | {"field_coverage"}
_BINDING_FIELDS = _BINDING_FIELDS_V3
_MODEL_FIELDS_V1 = {
    "display_name",
    "description",
    "model_kind",
    "lifecycle",
    "context_window_tokens",
    "max_input_tokens",
    "max_output_tokens",
    "input_modalities",
    "output_modalities",
    "supported_endpoints",
    "supported_features",
    "output_dimension_min",
    "output_dimension_max",
    "output_dimension_recommended",
}
_MODEL_FIELDS_V2 = _MODEL_FIELDS_V1 | {"aliases"}
_MODEL_FIELDS = _MODEL_FIELDS_V2 | {"pricing"}
_SOURCE_FIELDS = {"url", "fetched_at", "sha256"}
_SOURCE_DOCUMENT_FIELDS = {"kind", "url", "fetched_at", "sha256"}
_PROVIDER_ID = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,63}\Z")
_ROUTE_ID = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,63}\Z")
_GENERATION_PROTOCOLS = {
    "openai-compatible-chat",
    "openai-responses",
    "anthropic-messages",
    "google-interactions",
}
_MATCH_BASES = {
    "exact official ID",
    "documented alias",
    "Google models/ prefix",
    "known vendor namespace suffix",
}
_PROTOCOLS = {
    "decision": {"google-decisions"},
    "embedding": {"google-genai", "openai-compatible"},
}
_PROVIDERS = {"decision": {"gemini-decision"}, "embedding": None}
_MODEL_KINDS = {"decision": "decision", "embedding": "embedding"}
_LIFECYCLES = {"active", "deprecated", "preview", "shutdown", "unknown"}


class PublicModelBindingError(ValueError):
    pass


def public_model_bindings_path(profile_path):
    return Path(profile_path).with_name("public-model-bindings.json")


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PublicModelBindingError("Public model binding JSON has duplicate keys.")
        result[key] = value
    return result


def _non_empty_string(value, limit):
    return (
        isinstance(value, str)
        and bool(value)
        and len(value) <= limit
        and all(character.isprintable() for character in value)
    )


def _optional_limit(value, *, allow_zero=False):
    if value is None:
        return True
    if isinstance(value, bool) or not isinstance(value, int):
        return False
    return (0 if allow_zero else 1) <= value <= 1_000_000_000


def _string_list(value, *, item_limit, count_limit):
    return (
        isinstance(value, list)
        and len(value) <= count_limit
        and all(_non_empty_string(item, item_limit) for item in value)
    )


def _route_model_kind(route_id):
    return _MODEL_KINDS.get(route_id, "generation")


def _validate_model(model, route_id, *, schema_version=4):
    fields = {
        1: _MODEL_FIELDS_V1,
        2: _MODEL_FIELDS_V2,
        3: _MODEL_FIELDS_V2,
        4: _MODEL_FIELDS,
    }.get(schema_version)
    if not isinstance(model, dict) or set(model) != fields:
        raise PublicModelBindingError("Public model binding metadata is invalid.")
    for field, limit in (("display_name", 200), ("description", 1000)):
        if not isinstance(model[field], str) or len(model[field]) > limit:
            raise PublicModelBindingError("Public model binding metadata is invalid.")
    if schema_version >= 2 and (
        not _string_list(model["aliases"], item_limit=256, count_limit=32)
        or any(not _MODEL_ID.fullmatch(alias) for alias in model["aliases"])
    ):
        raise PublicModelBindingError("Public model aliases are invalid.")
    if schema_version >= 4:
        _validate_pricing(model["pricing"])
    if (
        not isinstance(model["model_kind"], str)
        or model["model_kind"] != _route_model_kind(route_id)
    ):
        raise PublicModelBindingError("Public model kind does not match its route.")
    if (
        not isinstance(model["lifecycle"], str)
        or model["lifecycle"] not in _LIFECYCLES
    ):
        raise PublicModelBindingError("Public model lifecycle is invalid.")
    for field in ("context_window_tokens", "max_input_tokens"):
        if not _optional_limit(model[field]):
            raise PublicModelBindingError("Public model token limit is invalid.")
    if not _optional_limit(model["max_output_tokens"], allow_zero=True):
        raise PublicModelBindingError("Public model output limit is invalid.")
    for field in ("input_modalities", "output_modalities"):
        if not _string_list(model[field], item_limit=64, count_limit=16):
            raise PublicModelBindingError("Public model modalities are invalid.")
    for field in ("supported_endpoints", "supported_features"):
        if not _string_list(model[field], item_limit=160, count_limit=32):
            raise PublicModelBindingError("Public model feature metadata is invalid.")
    for field in ("output_dimension_min", "output_dimension_max"):
        value = model[field]
        if value is not None and (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not 1 <= value <= 1_000_000
        ):
            raise PublicModelBindingError("Public model output dimensions are invalid.")
    recommended = model["output_dimension_recommended"]
    if (
        not isinstance(recommended, list)
        or len(recommended) > 16
        or any(
            isinstance(item, bool)
            or not isinstance(item, int)
            or not 1 <= item <= 1_000_000
            for item in recommended
        )
    ):
        raise PublicModelBindingError("Public model output dimensions are invalid.")
    if model["model_kind"] == "decision" and any(
        model[field] is not None
        for field in (
            "output_dimension_min",
            "output_dimension_max",
        )
    ):
        raise PublicModelBindingError("Decision model cannot declare embedding dimensions.")
    if model["model_kind"] == "embedding" and (
        model["output_dimension_max"] is None
        or (
            model["output_dimension_min"] is not None
            and model["output_dimension_min"] > model["output_dimension_max"]
        )
    ):
        raise PublicModelBindingError("Embedding output dimensions are invalid.")


def _validate_pricing(pricing):
    if not isinstance(pricing, list) or len(pricing) > 16:
        raise PublicModelBindingError("Public model pricing is invalid.")
    for table in pricing:
        if (
            not isinstance(table, dict)
            or set(table) != {"schedule", "columns", "rows"}
            or not _non_empty_string(table["schedule"], 200)
            or not _string_list(table["columns"], item_limit=200, count_limit=32)
            or not 2 <= len(table["columns"])
            or not isinstance(table["rows"], list)
            or not 1 <= len(table["rows"]) <= 64
        ):
            raise PublicModelBindingError("Public model pricing is invalid.")
        width = len(table["columns"])
        if any(
            not isinstance(row, list)
            or len(row) != width
            or any(
                not isinstance(value, str)
                or len(value) > 512
                or not all(character.isprintable() for character in value)
                for value in row
            )
            for row in table["rows"]
        ):
            raise PublicModelBindingError("Public model pricing is invalid.")


def _coverage_field_has_model_value(model, field):
    if field == "identity":
        return True
    if field in {"other_public_metadata", "tokenizer"}:
        return False
    if field == "pricing":
        return bool(model.get("pricing"))
    value = model.get(field)
    if field == "lifecycle" and value == "unknown":
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return bool(value)
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_field_coverage(coverage, model, available_source_hashes):
    model_kind = model.get("model_kind")
    if (
        not isinstance(coverage, dict)
        or set(coverage) != {"version", "fields"}
        or isinstance(coverage.get("version"), bool)
        or coverage.get("version") != 1
        or not isinstance(coverage.get("fields"), dict)
        or set(coverage["fields"]) != set(catalog_field_coverage_fields(model_kind))
    ):
        raise PublicModelBindingError("Public model field coverage is invalid.")
    for field, entry in coverage["fields"].items():
        if (
            not isinstance(entry, dict)
            or set(entry) != {"status", "source_sha256"}
            or entry.get("status")
            not in {"parsed", "source-only", "not-published", "unknown"}
            or not isinstance(entry.get("source_sha256"), list)
            or len(entry["source_sha256"]) > 16
            or any(
                not isinstance(value, str)
                or not _SHA256.fullmatch(value)
                or value not in available_source_hashes
                for value in entry["source_sha256"]
            )
            or len(set(entry["source_sha256"])) != len(entry["source_sha256"])
        ):
            raise PublicModelBindingError("Public model field coverage is invalid.")
        if (
            entry["status"] == "unknown"
            and entry["source_sha256"]
            or entry["status"] != "unknown"
            and not entry["source_sha256"]
        ):
            raise PublicModelBindingError(
                "Public model field coverage evidence is invalid."
            )
        if (
            entry["status"] == "parsed"
            and not _coverage_field_has_model_value(model, field)
        ):
            raise PublicModelBindingError(
                "Parsed public model field has no registered value."
            )


def _validate_record(record):
    if not isinstance(record, dict) or set(record) != _BINDING_FIELDS:
        raise PublicModelBindingError("Public model binding record is invalid.")
    route_id = record["route_id"]
    if not isinstance(route_id, str) or not (
        route_id in _PROTOCOLS or _ROUTE_ID.fullmatch(route_id)
    ):
        raise PublicModelBindingError("Public model binding route is invalid.")
    if not _non_empty_string(record["provider_id"], 80):
        raise PublicModelBindingError("Public model binding provider is invalid.")
    protocol = record["protocol"]
    expected_protocols = _PROTOCOLS.get(route_id, _GENERATION_PROTOCOLS)
    if not isinstance(protocol, str) or protocol not in expected_protocols:
        raise PublicModelBindingError("Public model binding protocol is invalid.")
    providers = _PROVIDERS.get(route_id)
    if providers is not None and record["provider_id"] not in providers:
        raise PublicModelBindingError("Public model binding provider is invalid.")
    if route_id not in _PROTOCOLS and record["provider_id"] != f"pool-{route_id}":
        raise PublicModelBindingError("Generation model route identity is invalid.")
    if (
        not isinstance(record["endpoint_sha256"], str)
        or not _SHA256.fullmatch(record["endpoint_sha256"])
        or not isinstance(record["request_model_id"], str)
        or not _MODEL_ID.fullmatch(record["request_model_id"])
        or not isinstance(record["official_provider"], str)
        or not isinstance(record["official_model_id"], str)
        or not _MODEL_ID.fullmatch(record["official_model_id"])
        or not isinstance(record["match_basis"], str)
        or record["match_basis"] not in _MATCH_BASES
    ):
        raise PublicModelBindingError("Public model binding identity is invalid.")
    if route_id == "decision" and record["request_model_id"] != "gemini-decision-1":
        raise PublicModelBindingError("Decision model route identity is invalid.")
    if route_id == "decision" and record["official_provider"] != "google":
        raise PublicModelBindingError("Decision model provider is invalid.")
    if route_id == "embedding":
        if record["protocol"] == "google-genai":
            provider_valid = (
                record["provider_id"] == "gemini"
                and record["official_provider"] == "google"
            )
        else:
            provider_valid = (
                bool(_PROVIDER_ID.fullmatch(record["provider_id"]))
                and record["provider_id"].lower() != "gemini"
                and not record["provider_id"].lower().startswith("pool-")
            )
        if not provider_valid:
            raise PublicModelBindingError("Embedding model route identity is invalid.")
    _validate_model(record["model"], route_id)
    source = record["source"]
    if not isinstance(source, dict) or set(source) != _SOURCE_FIELDS:
        raise PublicModelBindingError("Public model binding source is invalid.")
    if (
        not _allowed_url(record["official_provider"], source["url"])
        or not isinstance(source["fetched_at"], str)
        or not isinstance(source["sha256"], str)
        or not _SHA256.fullmatch(source["sha256"])
    ):
        raise PublicModelBindingError("Public model binding source is invalid.")
    source_documents = record["source_documents"]
    if (
        not isinstance(source_documents, list)
        or not 1 <= len(source_documents) <= 16
    ):
        raise PublicModelBindingError("Public model source list is invalid.")
    seen_source_urls = set()
    primary_source_found = False
    for item in source_documents:
        if (
            not isinstance(item, dict)
            or set(item) != _SOURCE_DOCUMENT_FIELDS
            or not isinstance(item["kind"], str)
            or item["kind"]
            not in {"index", "detail", "pricing", "capability", "model_card"}
            or not _allowed_url(record["official_provider"], item["url"])
            or not isinstance(item["fetched_at"], str)
            or not isinstance(item["sha256"], str)
            or not _SHA256.fullmatch(item["sha256"])
        ):
            raise PublicModelBindingError("Public model source list is invalid.")
        if item["url"] in seen_source_urls:
            raise PublicModelBindingError("Public model source list has duplicates.")
        seen_source_urls.add(item["url"])
        primary_source_found = primary_source_found or (
            item["url"] == source["url"]
            and item["fetched_at"] == source["fetched_at"]
            and item["sha256"] == source["sha256"]
        )
        try:
            datetime.fromisoformat(item["fetched_at"])
        except (TypeError, ValueError) as exc:
            raise PublicModelBindingError(
                "Public model source timestamp is invalid."
            ) from exc
    if not primary_source_found:
        raise PublicModelBindingError("Primary model source is missing from its source list.")
    _validate_field_coverage(
        record["field_coverage"],
        record["model"],
        {item["sha256"] for item in source_documents},
    )
    try:
        datetime.fromisoformat(source["fetched_at"])
        datetime.fromisoformat(record["saved_at"])
    except (TypeError, ValueError) as exc:
        raise PublicModelBindingError("Public model binding timestamp is invalid.") from exc
    return record


def _record_key(record):
    return tuple(
        record[field]
        for field in (
            "route_id",
            "provider_id",
            "protocol",
            "endpoint_sha256",
            "request_model_id",
        )
    )


def validate_public_model_bindings(snapshot):
    if (
        not isinstance(snapshot, dict)
        or set(snapshot) != {"version", "records"}
        or isinstance(snapshot["version"], bool)
        or not isinstance(snapshot["version"], int)
        or snapshot["version"] not in {1, 2, 3, 4}
        or not isinstance(snapshot["records"], list)
        or len(snapshot["records"]) > _MAX_RECORDS
    ):
        raise PublicModelBindingError("Public model binding registry is invalid.")
    seen = set()
    records = []
    for record in snapshot["records"]:
        if snapshot["version"] == 1:
            if not isinstance(record, dict) or set(record) != _BINDING_FIELDS_V1:
                raise PublicModelBindingError("Public model binding record is invalid.")
            if not isinstance(record.get("model"), dict) or not isinstance(
                record.get("source"), dict
            ):
                raise PublicModelBindingError("Public model binding record is invalid.")
            legacy = dict(record)
            legacy_model = dict(record["model"])
            _validate_model(
                legacy_model,
                record["route_id"],
                schema_version=1,
            )
            legacy_model["aliases"] = []
            legacy_model["pricing"] = []
            legacy["model"] = legacy_model
            legacy["source_documents"] = [
                {"kind": "detail", **record["source"]}
            ]
            record = legacy
        elif snapshot["version"] == 2:
            if not isinstance(record, dict) or set(record) != _BINDING_FIELDS_V2:
                raise PublicModelBindingError("Public model binding record is invalid.")
            record = dict(record)
        elif snapshot["version"] == 3:
            if not isinstance(record, dict) or set(record) != _BINDING_FIELDS_V3:
                raise PublicModelBindingError("Public model binding record is invalid.")
            record = dict(record)
        if snapshot["version"] in {2, 3}:
            model = record.get("model")
            if not isinstance(model, dict):
                raise PublicModelBindingError("Public model binding record is invalid.")
            _validate_model(
                model,
                record.get("route_id"),
                schema_version=snapshot["version"],
            )
            model = dict(model)
            model["pricing"] = []
            record["model"] = model
        if snapshot["version"] < 3:
            model = record.get("model")
            if not isinstance(model, dict):
                raise PublicModelBindingError("Public model binding record is invalid.")
            record["field_coverage"] = catalog_unknown_field_coverage(
                model.get("model_kind")
            )
        _validate_record(record)
        key = _record_key(record)
        if key in seen:
            raise PublicModelBindingError("Public model binding registry has duplicates.")
        seen.add(key)
        records.append(dict(record))
    encoded_size = len(
        json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    if encoded_size > _MAX_FILE_BYTES:
        raise PublicModelBindingError("Public model binding registry exceeds its size limit.")
    return records


def load_public_model_bindings(path):
    try:
        with open_regular_file(path, binary=True) as stream:
            raw = stream.read(_MAX_FILE_BYTES + 1)
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as exc:
        raise PublicModelBindingError(
            "Public model binding registry could not be read."
        ) from exc
    if len(raw) > _MAX_FILE_BYTES:
        raise PublicModelBindingError("Public model binding registry exceeds its size limit.")
    try:
        snapshot = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
        )
    except PublicModelBindingError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise PublicModelBindingError(
            "Public model binding registry is invalid JSON."
        ) from exc
    return validate_public_model_bindings(snapshot)


def build_public_model_binding(route, model, match_basis):
    """Build a route-bound record from one parsed official model detail."""
    if (
        not isinstance(route, dict)
        or not isinstance(route.get("route_id"), str)
        or not (
            route.get("route_id") in _PROTOCOLS
            or _ROUTE_ID.fullmatch(route.get("route_id", ""))
        )
        or not isinstance(model, dict)
        or not isinstance(model.get("provider"), str)
        or not model.get("identity_verified")
        or model.get("detail_status") != "parsed"
        or not model.get("source_document_sha256")
        or not model.get("source_document_fetched_at")
        or model.get("model_kind") != _route_model_kind(route["route_id"])
    ):
        raise PublicModelBindingError(
            "Verified model detail matching the selected route is required."
        )
    if route["route_id"] not in _PROTOCOLS and (
        route.get("provider_id") != f"pool-{route['route_id']}"
    ):
        raise PublicModelBindingError("Generation model route identity is invalid.")
    metadata = {field: model.get(field) for field in _MODEL_FIELDS}
    metadata["aliases"] = list(model.get("aliases", []))
    metadata["pricing"] = deepcopy(model.get("pricing", []))
    source = {
        "url": model.get("source_document_url") or model.get("source_url"),
        "fetched_at": model["source_document_fetched_at"],
        "sha256": model["source_document_sha256"],
    }
    source_documents = model.get("source_documents") or [
        {"kind": "detail", **source}
    ]
    record = {
        "route_id": route["route_id"],
        "provider_id": route["provider_id"],
        "protocol": route["protocol"],
        "endpoint_sha256": endpoint_fingerprint(route["base_url"]),
        "request_model_id": route["model"],
        "official_provider": model["provider"],
        "official_model_id": model["model_id"],
        "match_basis": match_basis,
        "model": metadata,
        "source": source,
        "source_documents": source_documents,
        "field_coverage": deepcopy(
            model.get("field_coverage")
            or catalog_unknown_field_coverage(model["model_kind"])
        ),
        "saved_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }
    return _validate_record(record)


def find_public_model_binding(records, route):
    try:
        endpoint_sha256 = endpoint_fingerprint(route["base_url"])
    except (KeyError, TypeError, ValueError):
        return None
    key = (
        route.get("route_id"),
        route.get("provider_id"),
        route.get("protocol"),
        endpoint_sha256,
        route.get("model"),
    )
    return next(
        (record for record in records if _record_key(record) == key),
        None,
    )


def save_public_model_binding(records, record):
    """Return a validated, idempotently updated registry record list."""
    _validate_record(record)
    updated = [saved for saved in records if _record_key(saved) != _record_key(record)]
    updated.append(record)
    validate_public_model_bindings({"version": 4, "records": updated})
    return updated


def remove_public_model_binding(records, route):
    existing = find_public_model_binding(records, route)
    if existing is None:
        return list(records), False
    return [record for record in records if record is not existing], True


def write_public_model_bindings(path, records):
    snapshot = {"version": 4, "records": records}
    validate_public_model_bindings(snapshot)
    content = json.dumps(
        snapshot,
        ensure_ascii=False,
        sort_keys=True,
        indent=2,
    ) + "\n"
    try:
        write_text_atomically(path, content)
    except (OSError, ValueError) as exc:
        raise PublicModelBindingError(
            "Public model binding registry could not be saved."
        ) from exc
