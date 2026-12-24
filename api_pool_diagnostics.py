"""Read-only, secret-free diagnostics for the saved API pool profile."""

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from api_pool_store import (
    CURRENT_PROFILE_VERSION,
    _profile_digest,
    _requires_http_consent,
    _validate,
    default_profile_path,
)
from utils import open_regular_file
from model_capability_store import (
    ModelCapabilityError,
    capability_registry_path,
    endpoint_fingerprint,
    find_capability,
    load_registry,
    tokenizer_compatibility_status,
    tokenizer_match_status,
    unknown_reasoning_capability,
)


_MAX_PROFILE_BYTES = 1024 * 1024
_CURRENT_VERSION = CURRENT_PROFILE_VERSION
_CURRENT_ROLES = (
    "ANNOTATION_MODEL",
    "KNOWLEDGE_MODEL",
    "KNOWLEDGE_REVIEW_MODEL",
    "METADATA_TRANSLATION_MODEL",
    "INITIAL_MODEL",
    "PROOFREAD_MODEL",
    "REWORK_MODEL",
    "REFLECTION_MODEL",
    "STYLE_MODEL",
)


@dataclass(frozen=True)
class ApiDiagnostic:
    code: str
    message: str


class _DuplicateJsonKey(ValueError):
    pass


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateJsonKey
        result[key] = value
    return result


def _diagnostic(code, message):
    return ApiDiagnostic(code=code, message=message)


def _validation_failure(exc):
    message = str(exc)
    if message == "生成协议尚未实现或不受支持。":
        return _diagnostic(
            "API_DIAG_UNSUPPORTED_PROTOCOL",
            "配置包含当前未实现的生成协议；请通过 /api 检查，未改动配置。",
        )
    if message in {
        "终审模型必须与初译模型使用不同的端点和模型。",
        "终审模型必须与初译、校对及返工模型使用不同的端点和模型。",
    }:
        return _diagnostic(
            "API_DIAG_MODEL_CONFLICT",
            "终审与初译、校对或返工职责指向相同端点/模型；请通过 /api 调整路由。",
        )
    if message in {
        "API 授权与职责不匹配。",
        "API 授权类别不足或包含未支持类别。",
    }:
        return _diagnostic(
            "API_DIAG_GRANT_MISMATCH",
            "数据类别授权与当前职责路由不匹配；请通过 /api 重新核对授权摘要。",
        )
    if "来源" in message or "model origin" in message.lower():
        return _diagnostic(
            "API_DIAG_ORIGIN_INVALID",
            "模型来源字段结构无效；请通过 /api 检查来源声明。",
        )
    return _diagnostic(
        "API_DIAG_PROFILE_INVALID",
        "profile 字段、职责、授权或 URL 结构无效；请通过 /api 检查配置。",
    )


def _read_profile(path):
    try:
        with open_regular_file(path, binary=True) as stream:
            if os.fstat(stream.fileno()).st_size > _MAX_PROFILE_BYTES:
                return None, _diagnostic(
                    "API_DIAG_PROFILE_TOO_LARGE",
                    "profile 超过本地诊断读取上限；未解析或修改文件。",
                )
            raw = stream.read(_MAX_PROFILE_BYTES + 1)
    except FileNotFoundError:
        return None, _diagnostic(
            "API_DIAG_PROFILE_MISSING",
            "未发现已保存的 API profile；可从 /api 新建配置。",
        )
    except ValueError:
        return None, _diagnostic(
            "API_DIAG_PROFILE_NOT_REGULAR",
            "配置路径不是可读取的普通文件；未读取其内容。",
        )
    except OSError:
        return None, _diagnostic(
            "API_DIAG_PROFILE_UNREADABLE",
            "无法读取 API profile；请检查本地文件权限和配置目录。",
        )

    if len(raw) > _MAX_PROFILE_BYTES:
        return None, _diagnostic(
            "API_DIAG_PROFILE_TOO_LARGE",
            "profile 超过本地诊断读取上限；未解析或修改文件。",
        )
    try:
        profile = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
        )
    except _DuplicateJsonKey:
        return None, _diagnostic(
            "API_DIAG_DUPLICATE_JSON_KEY",
            "profile 含重复 JSON 字段；请通过 /api 检查，诊断未输出原文。",
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        return None, _diagnostic(
            "API_DIAG_INVALID_JSON",
            "profile 不是有效的 UTF-8 JSON；诊断未输出原文。",
        )
    if not isinstance(profile, dict):
        return None, _diagnostic(
            "API_DIAG_PROFILE_INVALID",
            "profile 根结构不是对象；诊断未输出原文。",
        )
    return profile, None


def _endpoint_label(base_url):
    parsed = urlsplit(base_url)
    hostname = parsed.hostname or "unknown"
    if ":" in hostname and not hostname.startswith("["):
        hostname = f"[{hostname}]"
    if parsed.port is not None:
        hostname = f"{hostname}:{parsed.port}"
    return f"{parsed.scheme.lower()}://{hostname}"


def _safe_field(value, *, limit=160):
    rendered = "".join(
        character if character.isprintable() else f"\\u{ord(character):04x}"
        for character in value
    )
    if len(rendered) > limit:
        return rendered[: limit - 3] + "..."
    return rendered


def _validated_profile(profile):
    version = profile.get("version")
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version not in range(1, _CURRENT_VERSION + 1)
    ):
        return _diagnostic(
            "API_DIAG_SCHEMA_UNSUPPORTED",
            "profile schema 版本缺失或当前不受支持；请使用兼容版本的 /api 向导。",
        )

    pool = profile.get("pool")
    if not isinstance(pool, dict):
        return _diagnostic(
            "API_DIAG_PROFILE_INVALID",
            "API 池结构无效；诊断未输出 profile 内容。",
        )
    try:
        http_slots = {
            slot
            for slot, entry in pool.items()
            if isinstance(entry, dict)
            and _requires_http_consent(entry.get("base_url"))
        }
        embedding = profile.get("embedding")
        allow_http_embedding = (
            isinstance(embedding, dict)
            and embedding.get("protocol") == "openai-compatible"
            and _requires_http_consent(embedding.get("base_url"))
        )
        from pipeline import validate_provider_base_url

        _validate(
            profile,
            validate_provider_base_url,
            allow_insecure_http_slots=http_slots,
            allow_insecure_http_embedding=allow_http_embedding,
        )
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return _validation_failure(exc)
    except Exception:
        return _diagnostic(
            "API_DIAG_VALIDATOR_UNAVAILABLE",
            "本地配置校验器不可用；未读取凭据、联网或修改配置。",
        )
    return None


def load_api_profile_routes(path=None, *, include_profile_digest=False):
    """Load validated, non-secret route metadata without opening credential storage."""
    try:
        profile_path = Path(path) if path is not None else default_profile_path()
    except (OSError, TypeError, ValueError) as exc:
        raise ValueError("API profile location is unavailable.") from exc

    profile, failure = _read_profile(profile_path)
    if failure is not None:
        raise ValueError(failure.code)
    validation_failure = _validated_profile(profile)
    if validation_failure is not None:
        raise ValueError(validation_failure.code)

    routes = {
        slot: {
            "base_url": entry["base_url"],
            "model": entry["model"],
            "protocol": entry.get("protocol", "openai-compatible-chat"),
            "model_origin_class": entry.get("model_origin_class", "unknown"),
        }
        for slot, entry in profile["pool"].items()
    }
    if include_profile_digest:
        digest = _profile_digest(profile)
        for route in routes.values():
            route["profile_sha256"] = digest
    return routes


def load_api_profile_dedicated_model_routes(path=None):
    """Load non-secret Gemini Decision and embedding route metadata."""
    try:
        profile_path = Path(path) if path is not None else default_profile_path()
    except (OSError, TypeError, ValueError) as exc:
        raise ValueError("API profile location is unavailable.") from exc

    profile, failure = _read_profile(profile_path)
    if failure is not None:
        raise ValueError(failure.code)
    validation_failure = _validated_profile(profile)
    if validation_failure is not None:
        raise ValueError(validation_failure.code)

    google_api = "https://generativelanguage.googleapis.com"
    routes = {}
    decision = profile.get("decision")
    if decision is not None:
        routes["@decision"] = {
            "route_id": "decision",
            "provider_id": decision["provider"],
            "base_url": google_api,
            "model": decision["model"],
            "protocol": decision["protocol"],
            "model_origin_class": decision.get("model_origin_class", "unknown"),
        }
    embedding = profile.get("embedding")
    if embedding is not None:
        base_url = (
            google_api
            if embedding["protocol"] == "google-genai"
            else embedding["base_url"]
        )
        routes["@embedding"] = {
            "route_id": "embedding",
            "provider_id": embedding["provider"],
            "base_url": base_url,
            "model": embedding["model"],
            "protocol": embedding["protocol"],
            "model_origin_class": embedding.get("model_origin_class", "unknown"),
        }
    return routes


def load_api_profile_metadata_routes(path=None, *, verify_tokenizer=True):
    """Return active source-text routes with an exact registered capability."""
    if not isinstance(verify_tokenizer, bool):
        raise ValueError("API_DIAG_TOKENIZER_VALIDATION_INVALID")
    try:
        profile_path = Path(path) if path is not None else default_profile_path()
    except (OSError, TypeError, ValueError) as exc:
        raise ValueError("API_DIAG_PROFILE_LOCATION_UNKNOWN") from exc

    profile, failure = _read_profile(profile_path)
    if failure is not None:
        raise ValueError(failure.code)
    validation_failure = _validated_profile(profile)
    if validation_failure is not None:
        raise ValueError(validation_failure.code)

    try:
        records = load_registry(capability_registry_path(profile_path))
    except ModelCapabilityError as exc:
        raise ValueError("API_DIAG_CAPABILITY_REGISTRY_INVALID") from exc

    assignments = profile["assignments"]
    active_slots = set(assignments.values())
    if profile["fallback"]:
        active_slots.add(profile["fallback"])
    roles_by_slot = {}
    for role, slot in assignments.items():
        roles_by_slot.setdefault(slot, []).append(role)

    routes = []
    for slot in sorted(active_slots, key=str.casefold):
        provider_id = f"pool-{slot}"
        entry = profile["pool"][slot]
        grants = profile["grants"][provider_id]
        if "source_text" not in grants:
            continue
        protocol = entry.get("protocol", "openai-compatible-chat")
        endpoint_sha256 = endpoint_fingerprint(entry["base_url"])
        record = find_capability(
            records,
            provider_id,
            entry["model"],
            endpoint_sha256,
            protocol,
        )
        if record is None or record["protocol"] != protocol:
            continue
        tokenizer_status = (
            tokenizer_match_status(record) if verify_tokenizer else "match"
        )
        compatibility = tokenizer_compatibility_status(record)
        if tokenizer_status != "match" or compatibility != "exact":
            continue
        if (
            record["context_window_tokens"] is None
            or record["max_output_tokens"] is None
        ):
            continue
        capability_sha256 = hashlib.sha256(
            json.dumps(
                record,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        routes.append(
            {
                "slot": slot,
                "provider_id": provider_id,
                "model_id": entry["model"],
                "endpoint_sha256": endpoint_sha256,
                "endpoint_label": _endpoint_label(entry["base_url"]),
                "protocol": protocol,
                "model_origin_class": entry.get(
                    "model_origin_class",
                    "unknown",
                ),
                "roles": tuple(
                    sorted(roles_by_slot.get(slot, ()), key=str.casefold)
                ),
                "tokenizer_path": record["tokenizer_path"],
                "tokenizer_sha256": record["tokenizer_sha256"],
                "tokenizer_source_model_id": record.get(
                    "tokenizer_source_model_id", ""
                ),
                "tokenizer_compatibility": compatibility,
                "tokenizer_artifact_id": record.get(
                    "tokenizer_artifact_id", ""
                ),
                "context_window_tokens": record["context_window_tokens"],
                "max_output_tokens": record["max_output_tokens"],
                "capability_source_kind": record["source_kind"],
                "capability_sha256": capability_sha256,
            }
        )
    return routes


def load_api_profile_role_capability(
    path=None,
    *,
    role,
    verify_tokenizer=True,
    allow_input_limit_only=False,
    allow_approximate_tokenizer=False,
):
    """Resolve one assigned role's route and capability without secrets."""
    if (
        not isinstance(verify_tokenizer, bool)
        or not isinstance(allow_input_limit_only, bool)
        or not isinstance(allow_approximate_tokenizer, bool)
    ):
        raise ValueError("API_DIAG_TOKENIZER_VALIDATION_INVALID")
    if not isinstance(role, str) or (
        role not in _CURRENT_ROLES
        and role not in {"FINAL_REVIEW_MODEL", "COMPLEX_PROOFREAD_MODEL"}
    ):
        raise ValueError("API_DIAG_ROLE_INVALID")
    try:
        profile_path = Path(path) if path is not None else default_profile_path()
    except (OSError, TypeError, ValueError) as exc:
        raise ValueError("API_DIAG_PROFILE_LOCATION_UNKNOWN") from exc

    profile, failure = _read_profile(profile_path)
    if failure is not None:
        raise ValueError(failure.code)
    validation_failure = _validated_profile(profile)
    if validation_failure is not None:
        raise ValueError(validation_failure.code)

    assignments = profile["assignments"]
    slot = assignments.get(role)
    if role in {"KNOWLEDGE_MODEL", "KNOWLEDGE_REVIEW_MODEL"} and slot is None:
        slot = assignments.get("PROOFREAD_MODEL")
    if role == "REWORK_MODEL" and slot is None:
        slot = assignments.get("PROOFREAD_MODEL")
    if not isinstance(slot, str) or slot not in profile["pool"]:
        raise ValueError("API_DIAG_ROLE_ROUTE_MISSING")

    entry = profile["pool"][slot]
    provider_id = f"pool-{slot}"
    model_id = entry["model"]
    protocol = entry.get("protocol", "openai-compatible-chat")
    try:
        endpoint_sha256 = endpoint_fingerprint(entry["base_url"])
    except (KeyError, ModelCapabilityError) as exc:
        raise ValueError("API_DIAG_ROLE_ROUTE_INVALID") from exc

    registry_path = capability_registry_path(profile_path)
    try:
        records = load_registry(registry_path)
    except ModelCapabilityError as exc:
        raise ValueError("API_DIAG_CAPABILITY_REGISTRY_INVALID") from exc
    record = find_capability(
        records,
        provider_id,
        model_id,
        endpoint_sha256,
        protocol,
    )
    if record is None:
        raise ValueError("API_DIAG_CAPABILITY_UNKNOWN")
    if record["protocol"] != protocol:
        raise ValueError("API_DIAG_CAPABILITY_PROTOCOL_MISMATCH")

    tokenizer_status = (
        tokenizer_match_status(record) if verify_tokenizer else "match"
    )
    if tokenizer_status != "match":
        raise ValueError(
            {
                "unknown": "API_DIAG_TOKENIZER_UNKNOWN",
                "missing_or_invalid": "API_DIAG_TOKENIZER_INVALID",
                "mismatch": "API_DIAG_TOKENIZER_MISMATCH",
            }.get(tokenizer_status, "API_DIAG_TOKENIZER_INVALID")
        )
    tokenizer_compatibility = tokenizer_compatibility_status(record)
    if tokenizer_compatibility == "approximate":
        if not allow_approximate_tokenizer:
            raise ValueError("API_DIAG_TOKENIZER_APPROXIMATE")
    elif tokenizer_compatibility != "exact":
        raise ValueError("API_DIAG_TOKENIZER_COMPATIBILITY_UNKNOWN")
    context_window_tokens = record["context_window_tokens"]
    max_input_tokens = record.get("max_input_tokens")
    max_output_tokens = record["max_output_tokens"]
    has_input_limit = context_window_tokens is not None or (
        allow_input_limit_only and max_input_tokens is not None
    )
    if not has_input_limit or max_output_tokens is None:
        raise ValueError("API_DIAG_CAPABILITY_LIMITS_INCOMPLETE")

    record_digest = hashlib.sha256(
        json.dumps(
            record,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    return {
        "provider_id": provider_id,
        "model_id": model_id,
        "endpoint_sha256": endpoint_sha256,
        "protocol": protocol,
        "tokenizer_path": record["tokenizer_path"],
        "tokenizer_sha256": record["tokenizer_sha256"],
        "tokenizer_source_model_id": record["tokenizer_source_model_id"],
        "tokenizer_compatibility": tokenizer_compatibility,
        "tokenizer_artifact_id": record["tokenizer_artifact_id"],
        "context_window_tokens": context_window_tokens,
        "max_input_tokens": max_input_tokens,
        "max_output_tokens": max_output_tokens,
        "source_kind": record["source_kind"],
        "capability_sha256": record_digest,
    }


def load_api_profile_knowledge_capability(
    path=None,
    *,
    verify_tokenizer=True,
    allow_approximate_tokenizer=False,
):
    """Resolve the knowledge role, preserving its legacy proofread fallback."""
    try:
        return load_api_profile_role_capability(
            path,
            role="KNOWLEDGE_MODEL",
            verify_tokenizer=verify_tokenizer,
            allow_input_limit_only=True,
            allow_approximate_tokenizer=allow_approximate_tokenizer,
        )
    except ValueError as exc:
        code = str(exc)
        compatibility_codes = {
            "API_DIAG_ROLE_ROUTE_MISSING": "API_DIAG_KNOWLEDGE_ROUTE_MISSING",
            "API_DIAG_ROLE_ROUTE_INVALID": "API_DIAG_KNOWLEDGE_ROUTE_INVALID",
        }
        if code in compatibility_codes:
            raise ValueError(compatibility_codes[code]) from exc
        raise


def diagnose_api_pool(path=None):
    """Return safe local findings without loading credentials or making requests."""
    try:
        profile_path = Path(path) if path is not None else default_profile_path()
    except (OSError, TypeError, ValueError):
        return (
            _diagnostic(
                "API_DIAG_PROFILE_LOCATION_UNKNOWN",
                "无法定位本地 API profile；请检查本机配置目录设置。",
            ),
        )

    profile, failure = _read_profile(profile_path)
    if failure is not None:
        return (failure,)

    validation_failure = _validated_profile(profile)
    if validation_failure is not None:
        return (validation_failure,)

    version = profile["version"]
    findings = [
        _diagnostic(
            "API_DIAG_PROFILE_VALID",
            f"本地 profile 结构有效（schema v{version}）；诊断只读取非秘密字段。",
        )
    ]
    if version < _CURRENT_VERSION:
        findings.append(
            _diagnostic(
                "API_DIAG_LEGACY_SCHEMA",
                "profile 使用旧 schema；如需升级，请在 /api 中预览并显式确认迁移。",
            )
        )

    assignments = profile["assignments"]
    if version >= 12:
        current_roles = _CURRENT_ROLES
    elif version >= 11:
        current_roles = tuple(
            role for role in _CURRENT_ROLES
            if role != "METADATA_TRANSLATION_MODEL"
        )
    elif version >= 10:
        current_roles = tuple(
            role for role in _CURRENT_ROLES
            if role not in {
                "KNOWLEDGE_REVIEW_MODEL",
                "METADATA_TRANSLATION_MODEL",
            }
        )
    else:
        current_roles = tuple(
            role for role in _CURRENT_ROLES
            if role not in {
                "REWORK_MODEL",
                "KNOWLEDGE_REVIEW_MODEL",
                "METADATA_TRANSLATION_MODEL",
            }
        )
    missing_roles = [role for role in current_roles if role not in assignments]
    for role in current_roles:
        slot = assignments.get(role)
        if slot is None:
            continue
        entry = profile["pool"][slot]
        protocol = entry.get("protocol", "openai-compatible-chat (legacy default)")
        findings.append(
            _diagnostic(
                "API_DIAG_ROUTE",
                f"{role}: {slot} -> {_safe_field(entry['model'])}; "
                f"{protocol}; endpoint={_endpoint_label(entry['base_url'])}",
            )
        )
    if "FINAL_REVIEW_MODEL" in assignments:
        slot = assignments["FINAL_REVIEW_MODEL"]
        entry = profile["pool"][slot]
        findings.append(
            _diagnostic(
                "API_DIAG_ROUTE",
                f"FINAL_REVIEW_MODEL: {slot} -> {_safe_field(entry['model'])}; "
                f"{entry.get('protocol', 'openai-compatible-chat (legacy default)')}; "
                f"endpoint={_endpoint_label(entry['base_url'])}",
            )
        )
    if "COMPLEX_PROOFREAD_MODEL" in assignments:
        slot = assignments["COMPLEX_PROOFREAD_MODEL"]
        entry = profile["pool"][slot]
        findings.append(
            _diagnostic(
                "API_DIAG_ROUTE",
                f"COMPLEX_PROOFREAD_MODEL: {slot} -> "
                f"{_safe_field(entry['model'])}; "
                f"{entry.get('protocol', 'openai-compatible-chat (legacy default)')}; "
                f"endpoint={_endpoint_label(entry['base_url'])}",
            )
        )
    findings.append(
        _diagnostic(
            "API_DIAG_FALLBACK",
            f"备用 API：{profile['fallback'] or '未配置'}。",
        )
    )

    unknown_origins = []
    unknown_google_tiers = []
    incomplete_capabilities = []
    used_slots = set(assignments.values())
    if profile["fallback"]:
        used_slots.add(profile["fallback"])
    try:
        capability_records = load_registry(
            capability_registry_path(profile_path)
        )
        capability_registry_error = False
    except ModelCapabilityError:
        capability_records = []
        capability_registry_error = True
        findings.append(
            _diagnostic(
                "API_DIAG_CAPABILITY_REGISTRY_INVALID",
                "本机模型能力登记无法解析；未输出登记内容或路径。",
            )
        )
    for slot in sorted(used_slots, key=str.casefold):
        entry = profile["pool"][slot]
        origin = entry.get("model_origin_class", "unknown")
        verified_at = entry.get("model_origin_verified_at", "")
        date_text = f"，声明日期={verified_at}" if verified_at else ""
        http_note = (
            "；公网 HTTP 每次运行仍需单独确认"
            if _requires_http_consent(entry["base_url"])
            else ""
        )
        findings.append(
            _diagnostic(
                "API_DIAG_PROVIDER",
                f"{slot}: grants={','.join(profile['grants'][f'pool-{slot}'])}; "
                f"模型来源声明={origin}{date_text}{http_note}。",
            )
        )
        if origin == "unknown":
            unknown_origins.append(slot)
        if not capability_registry_error:
            provider_id = f"pool-{slot}"
            endpoint_sha256 = endpoint_fingerprint(entry["base_url"])
            capability = find_capability(
                capability_records,
                provider_id,
                entry["model"],
                endpoint_sha256,
                entry.get("protocol", "openai-compatible-chat"),
            )
            if capability is None:
                findings.append(
                    _diagnostic(
                        "API_DIAG_CAPABILITY_UNKNOWN",
                        f"{provider_id}/{_safe_field(entry['model'])}: "
                        "没有精确匹配的能力登记；保持未知。",
                    )
                )
            else:
                tokenizer_status = tokenizer_match_status(capability)
                tokenizer_compatibility = tokenizer_compatibility_status(
                    capability
                )
                context_tokens = (
                    capability["context_window_tokens"]
                    if capability["context_window_tokens"] is not None
                    else "unknown"
                )
                output_tokens = (
                    capability["max_output_tokens"]
                    if capability["max_output_tokens"] is not None
                    else "unknown"
                )
                tokenizer_name = (
                    _safe_field(Path(capability["tokenizer_path"]).name)
                    if capability["tokenizer_path"]
                    else "unknown"
                )
                reasoning = capability.get(
                    "reasoning",
                    unknown_reasoning_capability(),
                )
                findings.append(
                    _diagnostic(
                        "API_DIAG_CAPABILITY_DECLARED",
                        f"{provider_id}/{_safe_field(entry['model'])}: "
                        f"登记声明 context={context_tokens}, "
                        f"output={output_tokens}, source="
                        f"{capability['source_kind']}（未认证）, "
                        f"tokenizer={tokenizer_name}/{tokenizer_status}/"
                        f"{tokenizer_compatibility}, "
                        f"reasoning={reasoning['status']}, "
                        f"evidence_claim={reasoning['evidence_level']}。",
                    )
                )
                if tokenizer_status == "mismatch":
                    findings.append(
                        _diagnostic(
                            "API_DIAG_TOKENIZER_MISMATCH",
                            f"{provider_id}/{_safe_field(entry['model'])}: "
                            "tokenizer 文件摘要与登记不匹配；能力不可用于预检。",
                        )
                    )
                elif tokenizer_status == "missing_or_invalid":
                    findings.append(
                        _diagnostic(
                            "API_DIAG_TOKENIZER_MISSING",
                            f"{provider_id}/{_safe_field(entry['model'])}: "
                            "登记的 tokenizer 文件不可读或无效。",
                        )
                    )
                if tokenizer_compatibility == "approximate":
                    findings.append(
                        _diagnostic(
                            "API_DIAG_TOKENIZER_APPROXIMATE",
                            f"{provider_id}/{_safe_field(entry['model'])}: "
                            "tokenizer 来自近似型号；默认不用于知识预算，"
                            "须在计划与抽取命令显式 opt-in。",
                        )
                    )
                elif tokenizer_compatibility in {
                    "unknown",
                    "legacy_unverified",
                }:
                    findings.append(
                        _diagnostic(
                            "API_DIAG_TOKENIZER_COMPATIBILITY_UNKNOWN",
                            f"{provider_id}/{_safe_field(entry['model'])}: "
                            "tokenizer 文件与请求模型的适用关系未登记。",
                        )
                    )
                if (
                    tokenizer_status != "match"
                    or tokenizer_compatibility not in {"exact", "approximate"}
                    or capability["context_window_tokens"] is None
                    or capability["max_output_tokens"] is None
                ):
                    incomplete_capabilities.append(slot)

    if version >= 2 and profile["embedding"] is not None:
        embedding = profile["embedding"]
        if embedding["protocol"] == "openai-compatible":
            endpoint = _endpoint_label(embedding["base_url"])
            http_note = (
                "；公网 HTTP 每次运行仍需单独确认"
                if _requires_http_consent(embedding["base_url"])
                else ""
            )
        else:
            endpoint = "Google GenAI"
            http_note = ""
        google_details = ""
        if embedding["protocol"] == "google-genai":
            google_data_tier = embedding.get("google_data_tier", "unknown")
            if google_data_tier == "unknown":
                unknown_google_tiers.append("Embedding")
            dimensions = embedding.get("output_dimensionality")
            dimension_label = (
                "API 默认"
                if dimensions is None
                else str(dimensions)
            )
            google_details = (
                f"; Google 数据层级声明(未远端核验)="
                f"{google_data_tier}; "
                f"output_dimensionality={dimension_label}"
            )
        findings.append(
            _diagnostic(
                "API_DIAG_EMBEDDING",
                f"Embedding: {embedding['provider']}/{_safe_field(embedding['model'])}; "
                f"protocol={embedding['protocol']}; endpoint={endpoint}; "
                f"grant="
                f"{','.join(embedding['grants'])}; 来源声明="
                f"{embedding.get('model_origin_class', 'unknown')}"
                f"{google_details}{http_note}。",
            )
        )
        if embedding.get("model_origin_class", "unknown") == "unknown":
            unknown_origins.append("embedding")

    if version >= 7 and profile["decision"] is not None:
        decision = profile["decision"]
        google_data_tier = decision.get("google_data_tier", "unknown")
        if google_data_tier == "unknown":
            unknown_google_tiers.append("Decision")
        findings.append(
            _diagnostic(
                "API_DIAG_DECISION",
                f"Decision: {decision['provider']}/{_safe_field(decision['model'])}; "
                f"protocol={decision['protocol']}; "
                f"grant={','.join(decision['grants'])}; "
                f"来源声明={decision.get('model_origin_class', 'unknown')}; "
                "Google 数据层级声明(未远端核验)="
                f"{google_data_tier}。",
            )
        )
        if decision.get("model_origin_class", "unknown") == "unknown":
            unknown_origins.append("decision")

    if missing_roles:
        findings.append(
            _diagnostic(
                "API_DIAG_ROLE_MISSING",
                "未配置当前职责：" + ", ".join(missing_roles) + "。",
            )
        )
    else:
        findings.append(
            _diagnostic(
                "API_DIAG_LOCAL_PREFLIGHT_AVAILABLE",
                "当前生成职责路由齐全；仍须通过对应工作流的本地预检。",
            )
        )
    if unknown_origins:
        findings.append(
            _diagnostic(
                "API_DIAG_ORIGIN_UNKNOWN",
                "部分 Provider 来源声明为 unknown；高暴露请求仍按现有门禁拒绝。",
            )
        )
    if unknown_google_tiers:
        findings.append(
            _diagnostic(
                "API_DIAG_GOOGLE_TIER_UNKNOWN",
                "Google 数据层级仍为 unknown："
                f"{', '.join(unknown_google_tiers)}；对应真实请求会被运行时授权预检拒绝。",
            )
        )
    if incomplete_capabilities:
        findings.append(
            _diagnostic(
                "API_DIAG_CAPABILITY_INCOMPLETE",
                "部分模型能力登记缺少有效 tokenizer 或上下文/输出限制；预算预检保持阻断。",
            )
        )

    findings.extend(
        (
            _diagnostic(
                "API_DIAG_CAPABILITIES_UNKNOWN",
                "未精确匹配或未登记的能力保持未知；run 调用预算和费用上限仍须单独配置。",
            ),
            _diagnostic(
                "API_DIAG_EXTERNAL_UNVERIFIED",
                "未验证凭据库绑定/Key、端点连通性、实际模型身份、账户额度或服务能力；本次未联网。",
            ),
        )
    )
    return tuple(findings)
