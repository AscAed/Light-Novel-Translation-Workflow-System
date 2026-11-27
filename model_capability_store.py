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
_RECORD_FIELDS = {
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


def _validate_record(record):
    if not isinstance(record, dict) or set(record) != _RECORD_FIELDS:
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
    for field in ("context_window_tokens", "max_output_tokens"):
        value = record[field]
        if value is not None and not _positive_limit(value):
            raise ModelCapabilityError(f"Model capability {field} is invalid.")
    context_limit = record["context_window_tokens"]
    output_limit = record["max_output_tokens"]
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


def validate_registry(registry):
    if (
        not isinstance(registry, dict)
        or set(registry) != _REGISTRY_FIELDS
        or isinstance(registry.get("version"), bool)
        or not isinstance(registry.get("version"), int)
        or registry.get("version") != 1
        or not isinstance(registry.get("records"), list)
        or len(registry["records"]) > _MAX_RECORDS
    ):
        raise ModelCapabilityError("Model capability registry is invalid.")
    seen = set()
    for record in registry["records"]:
        _validate_record(record)
        key = (
            record["provider_id"],
            record["request_model_id"],
            record["endpoint_sha256"],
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
    registry = {"version": 1, "records": list(records)}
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


def find_capability(records, provider_id, model_id, endpoint_sha256):
    return next(
        (
            record
            for record in records
            if record["provider_id"] == provider_id
            and record["request_model_id"] == model_id
            and record["endpoint_sha256"] == endpoint_sha256
        ),
        None,
    )
