"""Non-secret, source-attributed model capability declarations."""

import ctypes
import hashlib
import ipaddress
import json
import os
import re
import stat
from datetime import date
from pathlib import Path
from pathlib import PureWindowsPath
from urllib.parse import parse_qsl, urlsplit

from api_protocols import SUPPORTED_GENERATION_PROTOCOLS
from api_pool_store import default_profile_path
from utils import open_regular_file, write_text_atomically


_MAX_REGISTRY_BYTES = 1024 * 1024
_MAX_RECORDS = 256
_MAX_TOKENIZER_BYTES = 64 * 1024 * 1024
_MAX_LIMIT = 1_000_000_000
_PROVIDER_ID = re.compile(r"pool-[A-Za-z][A-Za-z0-9_.-]{0,63}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_SOURCE_KINDS = {
    "unknown",
    "official_docs",
    "model_card",
    "provider_docs",
    "channel_docs",
    "user_supplied",
}
_SENSITIVE_REFERENCE = re.compile(
    r"(?:api[_-]?key|access[_-]?token|refresh[_-]?token|authorization|"
    r"credential[_-]?ref|client[_-]?secret|bearer)\s*[:=]|"
    r"sk-[A-Za-z0-9_-]{16,}|"
    r"TranslatorAI/(?:API|Embedding)/[0-9a-fA-F]{32}",
    re.IGNORECASE,
)
_SENSITIVE_QUERY_KEY = re.compile(
    r"(?:api[_-]?key|access[_-]?token|refresh[_-]?token|authorization|"
    r"credential|client[_-]?secret|password|signature|^key$|^token$)",
    re.IGNORECASE,
)
_REGISTRY_FIELDS = {"version", "records"}
_LEGACY_RECORD_FIELDS = {
    "provider_id",
    "request_model_id",
    "endpoint_sha256",
    "protocol",
    "tokenizer_path",
    "tokenizer_sha256",
    "context_window_tokens",
    "max_output_tokens",
    "source_kind",
    "source_reference",
    "source_checked_at",
}
_RECORD_FIELDS = _LEGACY_RECORD_FIELDS | {"reasoning"}
_RECORD_FIELDS_V3 = _RECORD_FIELDS | {"official_model_id", "field_sources"}
_RECORD_FIELDS_V4 = _RECORD_FIELDS_V3 | {"max_input_tokens"}
_RECORD_FIELDS_V5 = _RECORD_FIELDS_V4 | {
    "tokenizer_source_model_id",
    "tokenizer_compatibility",
    "tokenizer_artifact_id",
}
_TOKENIZER_COMPATIBILITIES = {
    "unknown",
    "exact",
    "approximate",
    "legacy_unverified",
}
_FIELD_SOURCE_NAMES_V3 = {
    "tokenizer",
    "context_window_tokens",
    "max_output_tokens",
}
_FIELD_SOURCE_NAMES = _FIELD_SOURCE_NAMES_V3 | {"max_input_tokens"}
_REASONING_FIELDS = {
    "status",
    "native_field",
    "intent_values",
    "evidence_level",
}
_REASONING_INTENTS = {"light", "medium", "high", "extra_high"}
_REASONING_EVIDENCE_LEVELS = {
    "unknown",
    "owner_declared",
    "documentation",
    "local_contract_test",
    "endpoint_test",
}
_NATIVE_REASONING_FIELDS = {
    "openai-compatible-chat": "reasoning_effort",
    "openai-responses": "reasoning.effort",
    "anthropic-messages": "output_config.effort",
    "google-interactions": "generation_config.thinking_level",
}
_GOOGLE_THINKING_LEVELS = {
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
}


class ModelCapabilityError(ValueError):
    pass


def capability_registry_path(profile_path=None):
    profile = Path(profile_path) if profile_path is not None else default_profile_path()
    return profile.with_name("model-capabilities.json")


def endpoint_fingerprint(base_url):
    if not isinstance(base_url, str) or not base_url:
        raise ModelCapabilityError("Provider endpoint is invalid.")
    try:
        parsed = urlsplit(base_url)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise ModelCapabilityError("Provider endpoint is invalid.") from exc
    if (
        parsed.scheme.lower() not in {"http", "https"}
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ModelCapabilityError("Provider endpoint is invalid.")
    host = hostname.lower()
    try:
        host = ipaddress.ip_address(host).compressed
    except ValueError:
        pass
    if (parsed.scheme.lower(), port) in {("http", 80), ("https", 443)}:
        port = None
    identity = (
        parsed.scheme.lower(),
        host,
        port,
        parsed.path.rstrip("/"),
    )
    return hashlib.sha256(
        json.dumps(identity, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()


def tokenizer_metadata(path):
    tokenizer_path = Path(path)
    try:
        if os.name == "nt":
            windows_path = PureWindowsPath(str(path))
            if windows_path.drive.startswith("\\\\"):
                raise ModelCapabilityError(
                    "Tokenizer JSON must be stored on a local drive."
                )
            if windows_path.drive:
                drive_type = ctypes.windll.kernel32.GetDriveTypeW(
                    f"{windows_path.drive}\\"
                )
                if drive_type == 4:
                    raise ModelCapabilityError(
                        "Tokenizer JSON must be stored on a local drive."
                    )
        if any(
            component.is_symlink()
            or (
                hasattr(component, "is_junction")
                and component.is_junction()
            )
            for component in (tokenizer_path, *tokenizer_path.parents)
        ):
            raise ModelCapabilityError(
                "Tokenizer JSON cannot be inside a linked directory."
            )
        resolved_path = tokenizer_path.resolve(strict=True)
        if not stat.S_ISREG(resolved_path.stat().st_mode):
            raise ModelCapabilityError(
                "Tokenizer JSON must be an existing regular file."
            )
        if resolved_path.stat().st_size > _MAX_TOKENIZER_BYTES:
            raise ModelCapabilityError("Tokenizer JSON exceeds the size limit.")
        from knowledge_batching import load_tokenizer_json

        _, digest = load_tokenizer_json(str(resolved_path))
    except ModelCapabilityError:
        raise
    except (OSError, RuntimeError, ValueError) as exc:
        raise ModelCapabilityError(
            "Tokenizer JSON is missing, unreadable, or invalid."
        ) from exc
    return str(resolved_path), digest


def tokenizer_match_status(record):
    tokenizer_path = record["tokenizer_path"]
    if not tokenizer_path:
        return "unknown"
    try:
        _, actual_digest = tokenizer_metadata(tokenizer_path)
    except ModelCapabilityError:
        return "missing_or_invalid"
    if actual_digest != record["tokenizer_sha256"]:
        return "mismatch"
    return "match"


def tokenizer_compatibility_status(record):
    if not record.get("tokenizer_path"):
        return "unknown"
    return record.get("tokenizer_compatibility", "legacy_unverified")


def _positive_limit(value):
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and 1 <= value <= _MAX_LIMIT
    )


def _validate_source_reference(reference):
    if _SENSITIVE_REFERENCE.search(reference):
        raise ModelCapabilityError(
            "Model capability source reference contains credential-like data."
        )
    if "://" not in reference:
        if PureWindowsPath(reference).is_absolute() or reference.startswith("\\\\"):
            raise ModelCapabilityError(
                "Model capability source reference cannot be a local path."
            )
        return
    try:
        parsed = urlsplit(reference)
        sensitive_query = any(
            _SENSITIVE_QUERY_KEY.search(key)
            for key, _ in parse_qsl(parsed.query, keep_blank_values=True)
        )
    except ValueError as exc:
        raise ModelCapabilityError(
            "Model capability source reference URL is invalid."
        ) from exc
    if (
        parsed.scheme.lower() not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or sensitive_query
    ):
        raise ModelCapabilityError(
            "Model capability source reference URL contains private fields."
        )


def unknown_reasoning_capability():
    return {
        "status": "unknown",
        "native_field": "",
        "intent_values": {
            "light": None,
            "medium": None,
            "high": None,
            "extra_high": None,
        },
        "evidence_level": "unknown",
    }


def native_reasoning_field(protocol):
    return _NATIVE_REASONING_FIELDS.get(protocol, "")


def _validate_reasoning_capability(reasoning, protocol, source_kind, source_reference,
                                   source_checked_at):
    if not isinstance(reasoning, dict) or set(reasoning) != _REASONING_FIELDS:
        raise ModelCapabilityError("Model reasoning capability fields are invalid.")
    status = reasoning["status"]
    native_field = reasoning["native_field"]
    intent_values = reasoning["intent_values"]
    evidence_level = reasoning["evidence_level"]
    if not isinstance(status, str) or status not in {
        "unknown",
        "supported",
        "unsupported",
    }:
        raise ModelCapabilityError("Model reasoning capability status is invalid.")
    if not isinstance(native_field, str):
        raise ModelCapabilityError("Model reasoning native field is invalid.")
    if (
        not isinstance(intent_values, dict)
        or set(intent_values) != _REASONING_INTENTS
    ):
        raise ModelCapabilityError("Model reasoning intent mapping is invalid.")
    for intent, value in intent_values.items():
        if value is None:
            continue
        if (
            not isinstance(value, str)
            or not value
            or value != value.strip()
            or len(value) > 32
            or not value.isascii()
            or _SENSITIVE_REFERENCE.search(value)
            or any(
                not (character.isalnum() or character in "_-")
                for character in value
            )
        ):
            raise ModelCapabilityError(
                f"Model reasoning value for {intent} is invalid."
            )
        if (
            protocol == "google-interactions"
            and value not in _GOOGLE_THINKING_LEVELS
        ):
            raise ModelCapabilityError(
                f"Model reasoning value for {intent} is invalid for Google."
            )
    if (
        not isinstance(evidence_level, str)
        or evidence_level not in _REASONING_EVIDENCE_LEVELS
    ):
        raise ModelCapabilityError("Model reasoning evidence level is invalid.")

    has_mapping = any(value is not None for value in intent_values.values())
    if status == "unknown":
        if (
            native_field
            or has_mapping
            or evidence_level != "unknown"
        ):
            raise ModelCapabilityError(
                "Unknown reasoning capability cannot include a mapping or evidence."
            )
        return

    if evidence_level == "unknown":
        raise ModelCapabilityError(
            "Declared reasoning support requires an evidence level."
        )
    if (
        source_kind == "unknown"
        or not source_reference.strip()
        or not source_checked_at
    ):
        raise ModelCapabilityError(
            "Declared reasoning support requires model capability evidence."
        )
    if status == "supported":
        if native_field != _NATIVE_REASONING_FIELDS.get(protocol):
            raise ModelCapabilityError(
                "Model reasoning field does not match the selected protocol."
            )
        if not has_mapping:
            raise ModelCapabilityError(
                "Supported reasoning capability requires an intent mapping."
            )
    elif native_field or has_mapping:
        raise ModelCapabilityError(
            "Unsupported reasoning capability cannot include a field or mapping."
        )


def _validate_record(record, version):
    expected_fields = (
        _RECORD_FIELDS_V5 if version >= 5
        else (
            _RECORD_FIELDS_V4 if version >= 4
            else (
                _RECORD_FIELDS_V3 if version >= 3
                else _RECORD_FIELDS if version >= 2 else _LEGACY_RECORD_FIELDS
            )
        )
    )
    if not isinstance(record, dict) or set(record) != expected_fields:
        raise ModelCapabilityError("Model capability record fields are invalid.")
    provider_id = record["provider_id"]
    model_id = record["request_model_id"]
    if not isinstance(provider_id, str) or not _PROVIDER_ID.fullmatch(provider_id):
        raise ModelCapabilityError("Model capability provider ID is invalid.")
    if (
        not isinstance(model_id, str)
        or not model_id
        or model_id != model_id.strip()
        or len(model_id) > 256
        or any(
            ord(character) < 0x20 or ord(character) == 0x7F
            for character in model_id
        )
    ):
        raise ModelCapabilityError("Model capability request model is invalid.")
    if (
        not isinstance(record["endpoint_sha256"], str)
        or not _SHA256.fullmatch(record["endpoint_sha256"])
    ):
        raise ModelCapabilityError("Model capability endpoint digest is invalid.")
    if record["protocol"] not in SUPPORTED_GENERATION_PROTOCOLS:
        raise ModelCapabilityError("Model capability protocol is unsupported.")
    tokenizer_path = record["tokenizer_path"]
    tokenizer_sha256 = record["tokenizer_sha256"]
    if not isinstance(tokenizer_path, str) or not isinstance(tokenizer_sha256, str):
        raise ModelCapabilityError("Model tokenizer fields are invalid.")
    if bool(tokenizer_path) != bool(tokenizer_sha256):
        raise ModelCapabilityError("Model tokenizer path and digest must be paired.")
    if tokenizer_path and not Path(tokenizer_path).is_absolute():
        raise ModelCapabilityError("Model tokenizer path must be absolute.")
    if tokenizer_path and not _SHA256.fullmatch(tokenizer_sha256):
        raise ModelCapabilityError("Model tokenizer digest is invalid.")
    if version >= 5:
        source_model_id = record["tokenizer_source_model_id"]
        compatibility = record["tokenizer_compatibility"]
        artifact_id = record["tokenizer_artifact_id"]
        if (
            not isinstance(source_model_id, str)
            or len(source_model_id) > 256
            or source_model_id != source_model_id.strip()
            or any(
                ord(character) < 0x20 or ord(character) == 0x7F
                for character in source_model_id
            )
        ):
            raise ModelCapabilityError("Tokenizer source model ID is invalid.")
        if (
            not isinstance(compatibility, str)
            or compatibility not in _TOKENIZER_COMPATIBILITIES
        ):
            raise ModelCapabilityError("Tokenizer compatibility is invalid.")
        if (
            not isinstance(artifact_id, str)
            or len(artifact_id) > 512
            or any(
                ord(character) < 0x20 or ord(character) == 0x7F
                for character in artifact_id
            )
        ):
            raise ModelCapabilityError("Tokenizer artifact ID is invalid.")
        if compatibility == "exact":
            if not tokenizer_path or source_model_id != model_id:
                raise ModelCapabilityError(
                    "Exact tokenizer compatibility must name the request model."
                )
        elif compatibility == "approximate":
            if (
                not tokenizer_path
                or not source_model_id
                or source_model_id == model_id
                or not artifact_id
            ):
                raise ModelCapabilityError(
                    "Approximate tokenizer compatibility requires a distinct "
                    "source model and artifact ID."
                )
        elif compatibility == "legacy_unverified":
            if not tokenizer_path or source_model_id or artifact_id:
                raise ModelCapabilityError(
                    "Legacy tokenizer compatibility cannot claim a source model."
                )
        elif source_model_id or artifact_id:
            raise ModelCapabilityError(
                "Unknown tokenizer compatibility cannot include an artifact."
            )
        if not tokenizer_path and (
            compatibility != "unknown" or source_model_id or artifact_id
        ):
            raise ModelCapabilityError(
                "Tokenizer identity cannot be set without a tokenizer file."
            )
    for field in ("context_window_tokens", "max_output_tokens"):
        value = record[field]
        if value is not None and not _positive_limit(value):
            raise ModelCapabilityError(f"Model capability {field} is invalid.")
    if version >= 4:
        max_input_tokens = record["max_input_tokens"]
        if max_input_tokens is not None and not _positive_limit(max_input_tokens):
            raise ModelCapabilityError("Model capability max_input_tokens is invalid.")
    context_limit = record["context_window_tokens"]
    output_limit = record["max_output_tokens"]
    input_limit = record.get("max_input_tokens")
    if (
        context_limit is not None
        and output_limit is not None
        and output_limit > context_limit
    ):
        raise ModelCapabilityError("Model output limit exceeds its context window.")
    source_kind = record["source_kind"]
    reference = record["source_reference"]
    checked_at = record["source_checked_at"]
    if not isinstance(source_kind, str) or source_kind not in _SOURCE_KINDS:
        raise ModelCapabilityError("Model capability source kind is invalid.")
    if (
        not isinstance(reference, str)
        or len(reference) > 1000
        or any(ord(character) < 32 and character not in "\t" for character in reference)
    ):
        raise ModelCapabilityError("Model capability source reference is invalid.")
    _validate_source_reference(reference)
    if not isinstance(checked_at, str):
        raise ModelCapabilityError("Model capability source date is invalid.")
    if source_kind == "unknown":
        if reference or checked_at:
            raise ModelCapabilityError(
                "Unknown model capability source cannot include evidence."
            )
    else:
        if not reference.strip():
            raise ModelCapabilityError("Model capability source reference is required.")
        try:
            parsed_date = date.fromisoformat(checked_at)
        except ValueError as exc:
            raise ModelCapabilityError(
                "Model capability source date must use YYYY-MM-DD."
            ) from exc
        if parsed_date.isoformat() != checked_at:
            raise ModelCapabilityError(
                "Model capability source date must use YYYY-MM-DD."
            )

    if version >= 2:
        _validate_reasoning_capability(
            record["reasoning"],
            record["protocol"],
            source_kind,
            reference,
            checked_at,
        )
    if version >= 3:
        official_id = record["official_model_id"]
        sources = record["field_sources"]
        if (
            not isinstance(official_id, str)
            or len(official_id) > 256
            or official_id != official_id.strip()
            or any(ord(c) < 32 or ord(c) == 127 for c in official_id)
        ):
            raise ModelCapabilityError("Official model ID is invalid.")
        source_fields = (
            _FIELD_SOURCE_NAMES if version >= 4 else _FIELD_SOURCE_NAMES_V3
        )
        if not isinstance(sources, dict) or set(sources) != source_fields:
            raise ModelCapabilityError("Model field sources are invalid.")
        for source in sources.values():
            if source is None:
                continue
            if not isinstance(source, dict) or set(source) != {"kind", "reference", "checked_at"}:
                raise ModelCapabilityError("Model field source is invalid.")
            if not isinstance(source["kind"], str) or source["kind"] not in _SOURCE_KINDS - {"unknown"}:
                raise ModelCapabilityError("Model field source kind is invalid.")
            reference = source["reference"]
            if not isinstance(reference, str) or not reference.strip() or len(reference) > 1000:
                raise ModelCapabilityError("Model field source reference is invalid.")
            _validate_source_reference(reference)
            try:
                if date.fromisoformat(source["checked_at"]).isoformat() != source["checked_at"]:
                    raise ValueError
            except (ValueError, TypeError):
                raise ModelCapabilityError("Model field source date is invalid.")


def validate_registry(registry):
    if (
        not isinstance(registry, dict)
        or set(registry) != _REGISTRY_FIELDS
        or isinstance(registry.get("version"), bool)
        or not isinstance(registry.get("version"), int)
        or registry.get("version") not in {1, 2, 3, 4, 5}
        or not isinstance(registry.get("records"), list)
        or len(registry["records"]) > _MAX_RECORDS
    ):
        raise ModelCapabilityError("Model capability registry is invalid.")
    version = registry["version"]
    seen = set()
    for record in registry["records"]:
        _validate_record(record, version)
        key = (
            record["provider_id"],
            record["request_model_id"],
            record["endpoint_sha256"],
            record["protocol"],
        )
        if key in seen:
            raise ModelCapabilityError(
                "Model capability registry contains a duplicate binding."
            )
        seen.add(key)
    return registry["records"]


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ModelCapabilityError("Model capability registry has duplicate JSON keys.")
        result[key] = value
    return result


def load_registry(path=None):
    registry_path = Path(path) if path is not None else capability_registry_path()
    try:
        with open_regular_file(registry_path, binary=True) as stream:
            if stream.seek(0, 2) > _MAX_REGISTRY_BYTES:
                raise ModelCapabilityError("Model capability registry exceeds its size limit.")
            stream.seek(0)
            raw = stream.read(_MAX_REGISTRY_BYTES + 1)
    except FileNotFoundError:
        return []
    except ModelCapabilityError:
        raise
    except (OSError, ValueError) as exc:
        raise ModelCapabilityError(
            "Model capability registry could not be read."
        ) from exc
    if len(raw) > _MAX_REGISTRY_BYTES:
        raise ModelCapabilityError("Model capability registry exceeds its size limit.")
    try:
        registry = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
        )
    except ModelCapabilityError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ModelCapabilityError("Model capability registry is invalid JSON.") from exc
    return validate_registry(registry)


def save_registry(records, path=None):
    registry_path = Path(path) if path is not None else capability_registry_path()
    if not isinstance(records, (list, tuple)):
        raise ModelCapabilityError("Model capability records must be a list.")
    normalized_records = []
    version = 5
    for record in records:
        if not isinstance(record, dict):
            raise ModelCapabilityError("Model capability record fields are invalid.")
        if set(record) == _LEGACY_RECORD_FIELDS:
            record = {
                **record,
                "reasoning": unknown_reasoning_capability(),
            }
        if version >= 3 and set(record) == _RECORD_FIELDS:
            legacy_source = None
            if record["source_kind"] != "unknown":
                legacy_source = {
                    "kind": record["source_kind"],
                    "reference": record["source_reference"],
                    "checked_at": record["source_checked_at"],
                }
            record = {
                **record,
                "official_model_id": "",
                "field_sources": {
                    "tokenizer": legacy_source if record["tokenizer_path"] else None,
                    "context_window_tokens": legacy_source if record["context_window_tokens"] is not None else None,
                    "max_output_tokens": legacy_source if record["max_output_tokens"] is not None else None,
                },
            }
        if version >= 4 and set(record) == _RECORD_FIELDS_V3:
            record = {
                **record,
                "max_input_tokens": None,
                "field_sources": {
                    **record["field_sources"],
                    "max_input_tokens": None,
                },
            }
        if version >= 5 and set(record) == _RECORD_FIELDS_V4:
            record = {
                **record,
                "tokenizer_source_model_id": "",
                "tokenizer_compatibility": (
                    "legacy_unverified"
                    if record["tokenizer_path"]
                    else "unknown"
                ),
                "tokenizer_artifact_id": "",
            }
        normalized_records.append(record)
    registry = {"version": version, "records": normalized_records}
    validate_registry(registry)
    content = json.dumps(
        registry,
        ensure_ascii=False,
        sort_keys=True,
        indent=2,
    ) + "\n"
    if len(content.encode("utf-8")) > _MAX_REGISTRY_BYTES:
        raise ModelCapabilityError("Model capability registry exceeds its size limit.")
    try:
        write_text_atomically(registry_path, content)
    except (OSError, ValueError) as exc:
        raise ModelCapabilityError(
            "Model capability registry could not be saved."
        ) from exc


def find_capability(records, provider_id, model_id, endpoint_sha256, protocol):
    return next(
        (
            record
            for record in records
            if record["provider_id"] == provider_id
            and record["request_model_id"] == model_id
            and record["endpoint_sha256"] == endpoint_sha256
            and record["protocol"] == protocol
        ),
        None,
    )
