"""Persist non-secret pool settings and system credential references."""

import hashlib
import ipaddress
import json
import os
import re
import stat
import sys
import tempfile
import uuid
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from api_protocols import (
    DEFAULT_GENERATION_PROTOCOL,
    SUPPORTED_GENERATION_PROTOCOLS,
)
from credential_store import CredentialStoreError, delete_secret, read_secret, write_secret
from embedding_provider import is_valid_gemini_embedding_dimensionality

_SLOT = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,63}\Z")
_PROVIDER = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
_API_TARGET = re.compile(r"TranslatorAI/API/[0-9a-f]{32}\Z")
_EMBEDDING_TARGET = re.compile(r"TranslatorAI/Embedding/[0-9a-f]{32}\Z")
_DECISION_TARGET = re.compile(r"TranslatorAI/Decision/[0-9a-f]{32}\Z")
_CLEANUP_RECORD_KIND = "api-pool-credential-cleanup"
CURRENT_PROFILE_VERSION = 15
SUPPORTED_PROFILE_VERSIONS = tuple(range(1, CURRENT_PROFILE_VERSION + 1))
_LEGACY_ROLES = {"INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL"}
_FINAL_REVIEW_ROLE = "FINAL_REVIEW_MODEL"
_REWORK_ROLE = "REWORK_MODEL"
_KNOWLEDGE_REVIEW_ROLE = "KNOWLEDGE_REVIEW_MODEL"
_METADATA_TRANSLATION_ROLE = "METADATA_TRANSLATION_MODEL"
_COMPLEX_PROOFREAD_ROLE = "COMPLEX_PROOFREAD_MODEL"
_V4_ROLES = {
    "ANNOTATION_MODEL",
    "KNOWLEDGE_MODEL",
    "INITIAL_MODEL",
    "PROOFREAD_MODEL",
    "REFLECTION_MODEL",
    "STYLE_MODEL",
}
_V10_ROLES = _V4_ROLES | {_REWORK_ROLE}
_V11_ROLES = _V10_ROLES | {_KNOWLEDGE_REVIEW_ROLE}
_V12_ROLES = _V11_ROLES | {_METADATA_TRANSLATION_ROLE}
_V13_ROLES = _V12_ROLES | {_COMPLEX_PROOFREAD_ROLE}
_CATEGORIES = {"source_text", "translation_text", "book_knowledge"}
_V1_FIELDS = {"version", "pool", "assignments", "fallback", "grants"}
_V2_FIELDS = _V1_FIELDS | {"embedding"}
_V3_FIELDS = _V2_FIELDS | {"decision"}
_V15_FIELDS = _V3_FIELDS | {"reasoning_intents"}
_UNSET_DECISION = object()
_UNSET_REASONING_INTENTS = object()
_REASONING_INTENTS = {"light", "medium", "high", "extra_high"}
_ORIGIN_CLASSES = {"domestic", "overseas", "unknown"}
_GOOGLE_DATA_TIERS = {"paid", "free_approved", "unknown"}
_GENERATION_PROTOCOL = DEFAULT_GENERATION_PROTOCOL
_MODEL_ORIGIN_FIELDS = {
    "model_origin_class",
    "model_producer",
    "model_origin_evidence",
    "model_origin_verified_at",
}
_SENSITIVE_MODEL_ORIGIN = re.compile(
    r"(?:api[_-]?key|access[_-]?token|refresh[_-]?token|authorization|"
    r"credential[_-]?ref|client[_-]?secret|password|bearer)\s*[:=]|"
    r"bearer\s+\S+|"
    r"sk-[A-Za-z0-9_-]{16,}|"
    r"TranslatorAI/(?:API|Embedding|Decision)/[0-9a-fA-F]{32}",
    re.IGNORECASE,
)
_LEGACY_ROLE_CATEGORIES = {
    "INITIAL_MODEL": frozenset({"source_text", "book_knowledge"}),
    "PROOFREAD_MODEL": frozenset(_CATEGORIES),
    "STYLE_MODEL": frozenset(_CATEGORIES),
    _FINAL_REVIEW_ROLE: frozenset(_CATEGORIES),
}
_V4_ROLE_CATEGORIES = {
    "ANNOTATION_MODEL": frozenset({"source_text", "book_knowledge"}),
    "KNOWLEDGE_MODEL": frozenset({"source_text", "book_knowledge"}),
    "INITIAL_MODEL": frozenset({"source_text", "book_knowledge"}),
    "PROOFREAD_MODEL": frozenset(_CATEGORIES),
    "REFLECTION_MODEL": frozenset(_CATEGORIES),
    "STYLE_MODEL": frozenset(_CATEGORIES),
    _FINAL_REVIEW_ROLE: frozenset(_CATEGORIES),
}
_V10_ROLE_CATEGORIES = {
    **_V4_ROLE_CATEGORIES,
    _REWORK_ROLE: frozenset(_CATEGORIES),
}
_V11_ROLE_CATEGORIES = {
    **_V10_ROLE_CATEGORIES,
    _KNOWLEDGE_REVIEW_ROLE: frozenset({"source_text", "book_knowledge"}),
}
_V12_ROLE_CATEGORIES = {
    **_V11_ROLE_CATEGORIES,
    _METADATA_TRANSLATION_ROLE: frozenset({"source_text"}),
}
_V13_ROLE_CATEGORIES = {
    **_V12_ROLE_CATEGORIES,
    _COMPLEX_PROOFREAD_ROLE: frozenset(_CATEGORIES),
}
_V14_ROLE_CATEGORIES = {
    **_V13_ROLE_CATEGORIES,
    "ANNOTATION_MODEL": frozenset(_CATEGORIES),
    "INITIAL_MODEL": frozenset(_CATEGORIES),
}


def _translation_context_grants_are_explicit(assignments, grants):
    required = {"source_text", "translation_text", "book_knowledge"}
    roles = ("ANNOTATION_MODEL", "INITIAL_MODEL")
    if (
        not isinstance(assignments, dict)
        or not isinstance(grants, dict)
        or not all(role in assignments for role in roles)
    ):
        return False
    return all(
        isinstance(
            grants.get(f"pool-{assignments[role]}"),
            (list, tuple, set, frozenset),
        )
        and required <= set(grants[f"pool-{assignments[role]}"])
        for role in roles
    )


def required_categories_for_role(role, *, version=4):
    if version in (1, 2, 3):
        role_categories = _LEGACY_ROLE_CATEGORIES
    elif version in (4, 5, 6, 7, 8, 9):
        role_categories = _V4_ROLE_CATEGORIES
    elif version == 10:
        role_categories = _V10_ROLE_CATEGORIES
    elif version == 11:
        role_categories = _V11_ROLE_CATEGORIES
    elif version == 12:
        role_categories = _V12_ROLE_CATEGORIES
    elif version == 13:
        role_categories = _V13_ROLE_CATEGORIES
    elif version >= 14:
        role_categories = _V14_ROLE_CATEGORIES
    else:
        raise ValueError("不支持的 API 池版本。")
    try:
        return set(role_categories[role])
    except KeyError as exc:
        raise ValueError(f"未知的生成职责：{role}") from exc


def provider_model_identity(entry):
    parsed = urlsplit(entry["base_url"])
    port = parsed.port
    if (parsed.scheme.lower(), port) in {("http", 80), ("https", 443)}:
        port = None
    return (
        parsed.scheme.lower(),
        (parsed.hostname or "").lower(),
        port,
        parsed.path.rstrip("/"),
        entry["model"],
    )


def _provider_models_are_independent(first, second):
    first_identity = provider_model_identity(first)
    second_identity = provider_model_identity(second)
    return (
        first_identity[:-1] != second_identity[:-1]
        and first_identity[-1] != second_identity[-1]
    )


def default_profile_path():
    if sys.platform == "win32":
        root = os.environ.get("LOCALAPPDATA")
        if not root:
            raise ValueError("无法找到 LOCALAPPDATA，不能持久化 API 配置。")
        config_root = Path(root)
    elif sys.platform.startswith("linux"):
        root = os.environ.get("XDG_CONFIG_HOME")
        if root:
            config_root = Path(root)
            if not config_root.is_absolute():
                raise ValueError("XDG_CONFIG_HOME 必须是绝对路径。")
        else:
            config_root = Path.home() / ".config"
    else:
        raise ValueError("API 配置持久化目前仅支持 Windows 和 Linux。")
    return config_root / "TranslatorAI" / "api-pool.json"


def _ensure_profile_directory(path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if sys.platform.startswith("linux") and path == default_profile_path():
        if path.parent.is_symlink():
            raise PermissionError("API 配置目录不能是符号链接。")
        mode = stat.S_IMODE(path.parent.stat().st_mode)
        if mode & 0o077:
            raise PermissionError(
                "API 配置目录权限必须仅允许当前用户访问；请检查 XDG 配置目录权限。"
            )


def _profile_digest(profile):
    return hashlib.sha256(
        json.dumps(
            profile,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()


def get_profile_digest(*, path=None):
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    if not isinstance(profile, dict):
        raise ValueError("API 配置结构无效。")
    return _profile_digest(profile)


def load_profile_credential(
    binding,
    *,
    path,
    expected_profile_sha256,
    slot=None,
):
    """Read one credential bound to the exact profile snapshot."""
    if binding not in {"pool", "embedding", "decision"}:
        raise ValueError("API 凭据绑定类型无效。")
    if not isinstance(expected_profile_sha256, str) or not re.fullmatch(
        r"[0-9a-f]{64}",
        expected_profile_sha256,
    ):
        raise ValueError("API 凭据 profile 摘要无效。")
    if binding == "pool":
        if not isinstance(slot, str) or not _SLOT.fullmatch(slot):
            raise ValueError("API 池凭据标识无效。")
    elif slot is not None:
        raise ValueError("专用 API 凭据不能指定池标识。")

    path = Path(path)
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    if not isinstance(profile, dict):
        raise ValueError("API 配置结构无效。")
    profile_sha256 = _profile_digest(profile)
    if profile_sha256 != expected_profile_sha256:
        raise ValueError("API 配置在本次运行期间已更改；请重新启动操作。")

    if binding == "pool":
        pool = profile.get("pool")
        if not isinstance(pool, dict):
            raise ValueError("API 池配置结构无效。")
        matches = [
            entry
            for name, entry in pool.items()
            if isinstance(name, str) and name.casefold() == slot.casefold()
        ]
        target_pattern = _API_TARGET
        label = "API"
    else:
        entry = profile.get(binding)
        matches = [] if entry is None else [entry]
        target_pattern = (
            _EMBEDDING_TARGET if binding == "embedding" else _DECISION_TARGET
        )
        label = "Embedding" if binding == "embedding" else "Decision"

    if len(matches) != 1 or not isinstance(matches[0], dict):
        raise ValueError(f"已保存的 {label} 凭据配置不存在。")
    credential_ref = matches[0].get("credential_ref")
    if not isinstance(credential_ref, str) or not target_pattern.fullmatch(
        credential_ref
    ):
        raise ValueError(f"已保存的 {label} 凭据引用无效。")
    try:
        stored = json.loads(read_secret(credential_ref))
    except (ValueError, TypeError, KeyError) as exc:
        raise ValueError(f"已保存的 {label} 凭据格式无效。") from exc
    if (
        not isinstance(stored, dict)
        or stored.get("profile_sha256") != profile_sha256
    ):
        raise ValueError(f"{label} 配置与凭据绑定不一致，请重新配置。")
    if not isinstance(stored.get("key"), str) or not stored["key"]:
        raise ValueError(f"已保存的 {label} API Key 为空。")
    return stored["key"]


def _requires_http_consent(url):
    try:
        parsed = urlsplit(url)
        hostname = parsed.hostname
    except (TypeError, ValueError) as exc:
        raise ValueError("Provider base URL is invalid.") from exc
    if parsed.scheme.lower() != "http" or not hostname:
        return False
    if hostname.lower() == "localhost":
        return False
    try:
        return not ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return True


def _validate_provider_url(validate_url, url, *, allow_insecure_http=False):
    if allow_insecure_http:
        return validate_url(url, allow_insecure_http=True)
    return validate_url(url)


def validate_model_origin_metadata(entry):
    origin_class = entry.get("model_origin_class")
    producer = entry.get("model_producer")
    evidence = entry.get("model_origin_evidence")
    verified_at = entry.get("model_origin_verified_at")
    if not isinstance(origin_class, str) or origin_class not in _ORIGIN_CLASSES:
        raise ValueError("模型来源类别必须是 domestic、overseas 或 unknown。")
    if any(
        not isinstance(value, str)
        for value in (producer, evidence, verified_at)
    ):
        raise ValueError("模型来源依据字段无效。")
    if origin_class == "unknown":
        if producer or evidence or verified_at:
            raise ValueError("来源未知时不能填写生产方或来源依据。")
        return
    if (
        not producer.strip()
        or len(producer) > 128
        or not evidence.strip()
        or len(evidence) > 1000
    ):
        raise ValueError("已分类模型必须填写生产方和来源依据。")
    if _SENSITIVE_MODEL_ORIGIN.search(producer) or _SENSITIVE_MODEL_ORIGIN.search(
        evidence
    ):
        raise ValueError("模型来源信息疑似包含凭据；请移除密钥后重试。")
    try:
        date.fromisoformat(verified_at)
    except ValueError as exc:
        raise ValueError("模型来源核验日期必须使用 YYYY-MM-DD。") from exc
    if len(verified_at) != 10:
        raise ValueError("模型来源核验日期必须使用 YYYY-MM-DD。")
    if date.fromisoformat(verified_at).isoformat() != verified_at:
        raise ValueError("模型来源核验日期必须使用 YYYY-MM-DD。")


def _validate_embedding(
    embedding,
    validate_url,
    *,
    version,
    allow_insecure_http=False,
):
    if embedding is None:
        return
    if not isinstance(embedding, dict):
        raise ValueError("嵌入配置无效。")
    protocol = embedding.get("protocol")
    if protocol == "google-genai":
        required = {"provider", "protocol", "model", "credential_ref", "grants"}
        if embedding.get("provider") != "gemini":
            raise ValueError("Google GenAI 嵌入 Provider 无效。")
        if version >= 8:
            required.add("google_data_tier")
        if version >= 9 and embedding.get("model") == "gemini-embedding-2":
            required.add("output_dimensionality")
    elif protocol == "openai-compatible":
        required = {
            "provider",
            "protocol",
            "base_url",
            "model",
            "credential_ref",
            "grants",
        }
        provider = embedding.get("provider")
        if (
            not isinstance(provider, str)
            or not _PROVIDER.fullmatch(provider)
            or provider.lower() == "gemini"
            or provider.lower().startswith("pool-")
        ):
            raise ValueError("OpenAI-compatible 嵌入 Provider ID 无效。")
        if not isinstance(allow_insecure_http, bool):
            raise ValueError("嵌入 HTTP 授权必须为布尔值。")
        _validate_provider_url(
            validate_url,
            embedding.get("base_url"),
            allow_insecure_http=allow_insecure_http,
        )
    else:
        raise ValueError("嵌入协议不受支持。")
    if version >= 5:
        required |= _MODEL_ORIGIN_FIELDS
    if set(embedding) != required:
        raise ValueError("嵌入配置字段无效。")
    if version >= 5:
        validate_model_origin_metadata(embedding)
    model = embedding.get("model")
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
        raise ValueError("嵌入模型 ID 无效。")
    if (
        protocol == "google-genai"
        and model == "gemini-embedding-2"
        and version >= 9
    ):
        dimensions = embedding.get("output_dimensionality")
        if dimensions is not None and not is_valid_gemini_embedding_dimensionality(
            dimensions
        ):
            raise ValueError(
                "Gemini Embedding 2 输出维度必须是 API 默认值或 128 到 3072 的整数。"
            )
    if not isinstance(embedding.get("credential_ref"), str) or not _EMBEDDING_TARGET.fullmatch(
        embedding["credential_ref"]
    ):
        raise ValueError("嵌入凭据引用无效。")
    grants = embedding.get("grants")
    if grants != ["source_text"]:
        raise ValueError("嵌入 Provider 必须且只能授权 source_text。")
    if protocol == "google-genai" and version >= 8:
        if embedding.get("google_data_tier") not in _GOOGLE_DATA_TIERS:
            raise ValueError("Google 嵌入配置必须确认数据处理层级。")


def _validate_decision(decision, *, require_google_data_tier=False):
    if decision is None:
        return
    if not isinstance(decision, dict):
        raise ValueError("Decision 配置无效。")
    required = {
        "provider",
        "protocol",
        "model",
        "credential_ref",
        "grants",
        *_MODEL_ORIGIN_FIELDS,
    }
    if require_google_data_tier:
        required.add("google_data_tier")
    if set(decision) != required:
        raise ValueError("Decision 配置字段无效。")
    if (
        decision["provider"] != "gemini-decision"
        or decision["protocol"] != "google-decisions"
        or decision["model"] != "gemini-decision-1"
    ):
        raise ValueError("Gemini Decision 协议或模型无效。")
    if (
        not isinstance(decision["credential_ref"], str)
        or not _DECISION_TARGET.fullmatch(decision["credential_ref"])
    ):
        raise ValueError("Decision 凭据引用无效。")
    if decision["grants"] != ["source_text", "translation_text"]:
        raise ValueError("Decision Provider 必须且只能授权原文和译文文本。")
    if (
        require_google_data_tier
        and decision["google_data_tier"] not in _GOOGLE_DATA_TIERS
    ):
        raise ValueError("Decision 配置中的 Google 数据层级无效。")
    validate_model_origin_metadata(decision)


def _validate(
    profile,
    validate_url,
    *,
    allow_insecure_http_slots=(),
    allow_insecure_http_embedding=False,
):
    if not isinstance(profile, dict):
        raise ValueError("API 池配置结构无效。")
    version = profile.get("version")
    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version not in SUPPORTED_PROFILE_VERSIONS
        or set(profile) != (
            _V1_FIELDS
            if version == 1
            else _V15_FIELDS
            if version >= 15
            else _V3_FIELDS
            if version >= 7
            else _V2_FIELDS
        )
    ):
        raise ValueError("API 池版本或配置结构无效。")
    pool, assignments, fallback, grants = (profile[k] for k in ("pool", "assignments", "fallback", "grants"))
    if not isinstance(pool, dict) or not pool:
        raise ValueError("API 池版本或列表无效。")
    if not isinstance(allow_insecure_http_slots, (set, frozenset, tuple, list)):
        raise ValueError("API HTTP 授权列表无效。")
    allow_insecure_http_slots = set(allow_insecure_http_slots)
    if any(not isinstance(slot, str) for slot in allow_insecure_http_slots):
        raise ValueError("API HTTP 授权列表无效。")
    if not allow_insecure_http_slots <= set(pool):
        raise ValueError("HTTP 授权引用了不存在的 API。")
    if not isinstance(allow_insecure_http_embedding, bool):
        raise ValueError("嵌入 HTTP 授权必须为布尔值。")
    if (
        allow_insecure_http_embedding
        and not isinstance(profile.get("embedding"), dict)
    ):
        raise ValueError("HTTP embedding 授权没有对应配置。")
    normalized_slots = [slot.casefold() for slot in pool if isinstance(slot, str)]
    if len(normalized_slots) != len(set(normalized_slots)):
        raise ValueError("API 池标识不能仅大小写不同。")
    for slot, entry in pool.items():
        if not isinstance(slot, str) or not _SLOT.fullmatch(slot) or not isinstance(entry, dict):
            raise ValueError("API 池标识无效。")
        expected_entry_fields = {"base_url", "model", "credential_ref"}
        if version >= 5:
            expected_entry_fields |= _MODEL_ORIGIN_FIELDS
        if version >= 6:
            expected_entry_fields.add("protocol")
        if set(entry) != expected_entry_fields:
            raise ValueError("API 池条目无效。")
        if (
            version >= 6
            and entry["protocol"] not in SUPPORTED_GENERATION_PROTOCOLS
        ):
            raise ValueError("生成协议尚未实现或不受支持。")
        if version >= 5:
            validate_model_origin_metadata(entry)
        allow_insecure_http = slot in allow_insecure_http_slots
        if allow_insecure_http and not _requires_http_consent(entry["base_url"]):
            raise ValueError("仅非 loopback HTTP endpoint 需要显式授权。")
        _validate_provider_url(
            validate_url,
            entry["base_url"],
            allow_insecure_http=allow_insecure_http,
        )
        model, ref = entry["model"], entry["credential_ref"]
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
            raise ValueError("模型 ID 无效。")
        if not isinstance(ref, str) or not _API_TARGET.fullmatch(ref):
            raise ValueError("凭据引用无效。")
    if version in (1, 2):
        valid_role_sets = (_LEGACY_ROLES,)
    elif version == 3:
        valid_role_sets = (_LEGACY_ROLES | {_FINAL_REVIEW_ROLE},)
    elif version == 4:
        valid_role_sets = (
            _V4_ROLES,
            _V4_ROLES | {_FINAL_REVIEW_ROLE},
        )
    elif version == 5:
        valid_role_sets = (
            _V4_ROLES,
            _V4_ROLES | {_FINAL_REVIEW_ROLE},
        )
    elif version in (6, 7, 8, 9):
        valid_role_sets = (
            _LEGACY_ROLES,
            _LEGACY_ROLES | {_FINAL_REVIEW_ROLE},
            _V4_ROLES,
            _V4_ROLES | {_FINAL_REVIEW_ROLE},
        )
    elif version == 10:
        valid_role_sets = (
            _V10_ROLES,
            _V10_ROLES | {_FINAL_REVIEW_ROLE},
        )
    elif version == 11:
        valid_role_sets = (
            _V11_ROLES,
            _V11_ROLES | {_FINAL_REVIEW_ROLE},
        )
    elif version == 12:
        valid_role_sets = (
            _V12_ROLES,
            _V12_ROLES | {_FINAL_REVIEW_ROLE},
        )
    elif version == 13:
        valid_role_sets = (
            _V12_ROLES,
            _V12_ROLES | {_FINAL_REVIEW_ROLE},
            _V13_ROLES,
            _V13_ROLES | {_FINAL_REVIEW_ROLE},
        )
    else:
        valid_role_sets = (
            _LEGACY_ROLES,
            _LEGACY_ROLES | {_FINAL_REVIEW_ROLE},
            _V4_ROLES,
            _V4_ROLES | {_FINAL_REVIEW_ROLE},
            _V10_ROLES,
            _V10_ROLES | {_FINAL_REVIEW_ROLE},
            _V11_ROLES,
            _V11_ROLES | {_FINAL_REVIEW_ROLE},
            _V12_ROLES,
            _V12_ROLES | {_FINAL_REVIEW_ROLE},
            _V13_ROLES,
            _V13_ROLES | {_FINAL_REVIEW_ROLE},
        )
    if not isinstance(assignments, dict) or set(assignments) not in valid_role_sets:
        raise ValueError("职责分配无效。")
    if any(not isinstance(v, str) or v not in pool for v in assignments.values()):
        raise ValueError("职责引用了不存在的 API。")
    if version >= 15:
        reasoning_intents = profile["reasoning_intents"]
        if (
            not isinstance(reasoning_intents, dict)
            or not set(reasoning_intents) <= set(assignments)
            or any(
                not isinstance(role, str)
                or not isinstance(intent, str)
                or intent not in _REASONING_INTENTS
                for role, intent in reasoning_intents.items()
            )
        ):
            raise ValueError("职责推理意图无效。")
    if version >= 13 and _COMPLEX_PROOFREAD_ROLE in assignments:
        complex_entry = pool[assignments[_COMPLEX_PROOFREAD_ROLE]]
        if complex_entry.get("model_origin_class") != "overseas":
            raise ValueError(
                "复杂校对模型必须显式分类为 overseas；来源未知或 domestic 时不能绑定高暴露数据。"
            )
        if not _provider_models_are_independent(
            complex_entry,
            pool[assignments["PROOFREAD_MODEL"]],
        ):
            raise ValueError(
                "复杂校对模型必须使用不同的 endpoint 和 model ID。"
            )
    if version >= 3 and _FINAL_REVIEW_ROLE in assignments:
        reviewer_identity = provider_model_identity(
            pool[assignments[_FINAL_REVIEW_ROLE]]
        )
        translator_identities = {
            provider_model_identity(pool[assignments["INITIAL_MODEL"]])
        }
        translator_identities.add(
            provider_model_identity(pool[assignments["PROOFREAD_MODEL"]])
        )
        if _REWORK_ROLE in assignments:
            translator_identities.add(
                provider_model_identity(pool[assignments[_REWORK_ROLE]])
            )
        if _COMPLEX_PROOFREAD_ROLE in assignments:
            translator_identities.add(
                provider_model_identity(pool[assignments[_COMPLEX_PROOFREAD_ROLE]])
            )
        if reviewer_identity in translator_identities:
            raise ValueError(
                "终审模型必须与初译、校对及返工模型使用不同的端点和模型。"
            )
        if _COMPLEX_PROOFREAD_ROLE in assignments and not (
            _provider_models_are_independent(
                pool[assignments[_FINAL_REVIEW_ROLE]],
                pool[assignments[_COMPLEX_PROOFREAD_ROLE]],
            )
        ):
            raise ValueError(
                "复杂校对模型必须使用不同的 endpoint 和 model ID。"
            )
    if not isinstance(fallback, str) or (fallback and (fallback not in pool or fallback in assignments.values())):
        raise ValueError("备用 API 无效。")
    if not isinstance(grants, dict):
        raise ValueError("API 授权无效。")
    used = set(assignments.values()) | ({fallback} if fallback else set())
    if set(grants) != {f"pool-{slot}" for slot in used}:
        raise ValueError("API 授权与职责不匹配。")
    for slot in used:
        categories = grants[f"pool-{slot}"]
        if not isinstance(categories, list) or any(not isinstance(c, str) for c in categories):
            raise ValueError("API 授权类别无效。")
        required = set()
        for role, assigned in assignments.items():
            if assigned == slot:
                required |= required_categories_for_role(role, version=version)
        if slot == fallback:
            required |= _CATEGORIES
        if not required <= set(categories) or not set(categories) <= _CATEGORIES:
            raise ValueError("API 授权类别不足或包含未支持类别。")
    if version >= 2:
        if (
            allow_insecure_http_embedding
            and profile["embedding"].get("protocol") != "openai-compatible"
        ):
            raise ValueError("仅 OpenAI-compatible embedding 支持 HTTP 授权。")
        _validate_embedding(
            profile["embedding"],
            validate_url,
            version=version,
            allow_insecure_http=allow_insecure_http_embedding,
        )
    if version >= 7:
        _validate_decision(
            profile["decision"],
            require_google_data_tier=version >= 8,
        )


def _cleanup_record_pattern(path):
    return re.compile(
        rf"\.{re.escape(path.name)}\.cleanup-[0-9a-f]{{32}}\.json\Z"
    )


def _load_credential_cleanup_records(path, directory_entries=None):
    path = Path(path)
    if directory_entries is None:
        directory_entries = (
            tuple(path.parent.iterdir()) if path.parent.is_dir() else ()
        )
    pattern = _cleanup_record_pattern(path)
    records = []
    for candidate in directory_entries:
        if (
            not candidate.is_file()
            or candidate.is_symlink()
            or not pattern.fullmatch(candidate.name)
        ):
            continue
        with candidate.open(encoding="utf-8") as stream:
            record = json.load(stream)
        refs = record.get("credential_refs") if isinstance(record, dict) else None
        if (
            not isinstance(record, dict)
            or set(record) != {"kind", "version", "credential_refs"}
            or record.get("kind") != _CLEANUP_RECORD_KIND
            or record.get("version") != 1
            or isinstance(record.get("version"), bool)
            or not isinstance(refs, list)
            or not refs
            or any(
                not isinstance(ref, str)
                or not (
                    _API_TARGET.fullmatch(ref)
                    or _EMBEDDING_TARGET.fullmatch(ref)
                    or _DECISION_TARGET.fullmatch(ref)
                )
                for ref in refs
            )
        ):
            raise ValueError(
                f"API 凭据清理记录格式无效：{candidate.name}"
            )
        records.append((candidate, tuple(dict.fromkeys(refs))))
    return records


def _write_credential_cleanup_record(path, refs):
    path = Path(path)
    refs = tuple(sorted(set(refs)))
    if not refs:
        return None
    if any(
        not isinstance(ref, str)
        or not (
            _API_TARGET.fullmatch(ref)
            or _EMBEDDING_TARGET.fullmatch(ref)
            or _DECISION_TARGET.fullmatch(ref)
        )
        for ref in refs
    ):
        raise ValueError("API 凭据清理记录只能包含向导凭据引用。")
    target = path.with_name(
        f".{path.name}.cleanup-{uuid.uuid4().hex}.json"
    )
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.cleanup-tmp-",
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump(
                {
                    "kind": _CLEANUP_RECORD_KIND,
                    "version": 1,
                    "credential_refs": refs,
                },
                stream,
                ensure_ascii=True,
                separators=(",", ":"),
            )
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
        return target
    except BaseException:
        if temporary is not None and temporary.exists():
            try:
                temporary.unlink()
            except OSError:
                pass
        raise


def retry_pending_credential_cleanup(*, path=None):
    """Retry obsolete wizard credentials without touching the active profile."""
    path = Path(path) if path is not None else default_profile_path()
    protected_refs = set()
    if path.exists():
        with path.open(encoding="utf-8") as stream:
            protected_refs.update(_credential_refs(json.load(stream)))
    records = _load_credential_cleanup_records(path)
    if not records:
        return False

    pending_refs = {
        ref
        for _, refs in records
        for ref in refs
        if ref not in protected_refs
    }
    failures = []
    for ref in sorted(pending_refs):
        try:
            delete_secret(ref)
        except Exception:
            failures.append(ref)
    if failures:
        names = ", ".join(record.name for record, _ in records)
        raise CredentialStoreError(
            f"旧 API 凭据清理仍未完成，共 {len(failures)} 项；"
            f"待处理记录为 {names}。"
        )
    for record, _ in records:
        record.unlink()
    return True


def save_profile(
    pool,
    assignments,
    fallback,
    grants,
    keys,
    validate_url,
    *,
    embedding=None,
    decision=None,
    reasoning_intents=None,
    path=None,
    profile_version=None,
):
    path = Path(path) if path is not None else default_profile_path()
    if set(keys) != set(pool) or any(not isinstance(v, str) or not v for v in keys.values()):
        raise ValueError("API Key 缺失。")
    assignment_roles = set(assignments) if isinstance(assignments, dict) else set()
    requires_google_data_tier = decision is not None or (
        isinstance(embedding, dict)
        and embedding.get("protocol") == "google-genai"
    )
    requires_embedding_dimensions = (
        isinstance(embedding, dict)
        and embedding.get("protocol") == "google-genai"
        and embedding.get("model") == "gemini-embedding-2"
        and "output_dimensionality" in embedding
    )
    if profile_version is not None:
        version = profile_version
        if requires_google_data_tier and version < 8:
            version = 8
        if requires_embedding_dimensions and version < 9:
            version = 9
        if _METADATA_TRANSLATION_ROLE in assignment_roles:
            version = max(version, 12)
        if _COMPLEX_PROOFREAD_ROLE in assignment_roles:
            version = max(version, 13)
        elif _KNOWLEDGE_REVIEW_ROLE in assignment_roles:
            version = max(version, 11)
        elif _REWORK_ROLE in assignment_roles:
            version = max(version, 10)
    elif _V13_ROLES <= assignment_roles and assignment_roles <= (
        _V13_ROLES | {_FINAL_REVIEW_ROLE}
    ):
        version = 13
    elif _V12_ROLES <= assignment_roles and assignment_roles <= (
        _V12_ROLES | {_FINAL_REVIEW_ROLE}
    ):
        version = 12
    elif _V11_ROLES <= assignment_roles and assignment_roles <= (
        _V11_ROLES | {_FINAL_REVIEW_ROLE}
    ):
        version = 11
    elif _V10_ROLES <= assignment_roles and assignment_roles <= (
        _V10_ROLES | {_FINAL_REVIEW_ROLE}
    ):
        version = 10
    elif _V4_ROLES <= assignment_roles and assignment_roles <= (
        _V4_ROLES | {_FINAL_REVIEW_ROLE}
    ):
        version = (
            9
            if requires_embedding_dimensions
            else 8 if requires_google_data_tier else 6
        )
    elif decision is not None:
        version = 9 if requires_embedding_dimensions else 8
    elif requires_embedding_dimensions:
        version = 9
    elif requires_google_data_tier:
        version = 8
    elif assignment_roles == (_LEGACY_ROLES | {_FINAL_REVIEW_ROLE}):
        version = 3
    else:
        version = 2
    if _METADATA_TRANSLATION_ROLE in assignment_roles:
        version = max(version, 12)
    if _COMPLEX_PROOFREAD_ROLE in assignment_roles:
        version = max(version, 13)
    elif _KNOWLEDGE_REVIEW_ROLE in assignment_roles:
        version = max(version, 11)
    elif _REWORK_ROLE in assignment_roles:
        version = max(version, 10)
    if profile_version is None and _translation_context_grants_are_explicit(
        assignments,
        grants,
    ):
        version = max(version, 14)
    if reasoning_intents is not None:
        version = max(version, 15)
    allowed_http_slots = set()
    entries = {}
    for slot, entry in pool.items():
        allow_insecure_http = entry.get("allow_insecure_http", False)
        if not isinstance(allow_insecure_http, bool):
            raise ValueError("API HTTP 授权必须为布尔值。")
        if allow_insecure_http:
            allowed_http_slots.add(slot)
        saved_entry = {"base_url": entry["base_url"], "model": entry["model"]}
        if version >= 5:
            for field in _MODEL_ORIGIN_FIELDS:
                saved_entry[field] = entry.get(
                    field,
                    "unknown" if field == "model_origin_class" else "",
                )
        if version >= 6:
            protocol = entry.get("protocol", _GENERATION_PROTOCOL)
            if not isinstance(protocol, str):
                raise ValueError("生成协议无效。")
            saved_entry["protocol"] = protocol
        saved_entry["credential_ref"] = (
            f"TranslatorAI/API/{uuid.uuid4().hex}"
        )
        entries[slot] = saved_entry
    embedding_entry = None
    embedding_key = None
    if embedding is not None:
        if not isinstance(embedding, dict):
            raise ValueError("嵌入配置无效。")
        embedding_key = embedding.get("api_key")
        if not isinstance(embedding_key, str) or not embedding_key:
            raise ValueError("嵌入 API Key 缺失。")
        embedding_entry = {
            key: value
            for key, value in embedding.items()
            if key not in {"api_key", "allow_insecure_http"}
        }
        if (
            version >= 8
            and embedding_entry.get("protocol") == "google-genai"
        ):
            embedding_entry.setdefault("google_data_tier", "unknown")
        if (
            version >= 9
            and embedding_entry.get("protocol") == "google-genai"
            and embedding_entry.get("model") == "gemini-embedding-2"
        ):
            embedding_entry.setdefault("output_dimensionality", None)
        if version < 5:
            embedding_entry = {
                key: value
                for key, value in embedding_entry.items()
                if key not in _MODEL_ORIGIN_FIELDS
            }
        else:
            for field in _MODEL_ORIGIN_FIELDS:
                embedding_entry.setdefault(
                    field,
                    "unknown" if field == "model_origin_class" else "",
                )
        embedding_entry["credential_ref"] = (
            f"TranslatorAI/Embedding/{uuid.uuid4().hex}"
        )
    decision_entry = None
    decision_key = None
    if decision is not None:
        if not isinstance(decision, dict):
            raise ValueError("Decision 配置无效。")
        decision_key = decision.get("api_key")
        if not isinstance(decision_key, str) or not decision_key:
            raise ValueError("Decision API Key 缺失。")
        decision_entry = {
            key: value for key, value in decision.items() if key != "api_key"
        }
        if version >= 8:
            decision_entry.setdefault("google_data_tier", "unknown")
        decision_entry["credential_ref"] = (
            f"TranslatorAI/Decision/{uuid.uuid4().hex}"
        )
    profile = {
        "version": version,
        "pool": entries,
        "assignments": assignments,
        "fallback": fallback,
        "grants": grants,
        "embedding": embedding_entry,
    }
    if version >= 7:
        profile["decision"] = decision_entry
    if version >= 15:
        profile["reasoning_intents"] = (
            {} if reasoning_intents is None else dict(reasoning_intents)
        )
    allow_insecure_http_embedding = (
        embedding.get("allow_insecure_http", False)
        if embedding is not None
        else False
    )
    if not isinstance(allow_insecure_http_embedding, bool):
        raise ValueError("嵌入 HTTP 授权必须为布尔值。")
    _validate(
        profile,
        validate_url,
        allow_insecure_http_slots=allowed_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    _ensure_profile_directory(path)
    digest = _profile_digest(profile)
    written_refs = []
    temporary = None
    try:
        for slot, entry in entries.items():
            written_refs.append(entry["credential_ref"])
            write_secret(entry["credential_ref"], json.dumps(
                {"profile_sha256": digest, "key": keys[slot]}, ensure_ascii=False
            ))
        if embedding_entry is not None:
            written_refs.append(embedding_entry["credential_ref"])
            write_secret(
                embedding_entry["credential_ref"],
                json.dumps(
                    {"profile_sha256": digest, "key": embedding_key},
                    ensure_ascii=False,
                ),
            )
        if decision_entry is not None:
            written_refs.append(decision_entry["credential_ref"])
            write_secret(
                decision_entry["credential_ref"],
                json.dumps(
                    {"profile_sha256": digest, "key": decision_key},
                    ensure_ascii=False,
                ),
            )
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".api-pool-", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(profile, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException as save_error:
        cleanup_failed = False
        for ref in written_refs:
            try:
                delete_secret(ref)
            except Exception:
                cleanup_failed = True
        if temporary is not None and temporary.exists():
            try:
                temporary.unlink()
            except OSError:
                cleanup_failed = True
        if cleanup_failed:
            cleanup_record = None
            try:
                cleanup_record = _write_credential_cleanup_record(
                    path,
                    written_refs,
                )
            except Exception:
                pass
            recovery = (
                f"恢复记录为 {cleanup_record.name}。"
                if cleanup_record is not None
                else "未能保存恢复记录，请检查系统密钥库中的 TranslatorAI 凭据项。"
            )
            raise CredentialStoreError(
                f"API 配置保存失败，且部分新建凭据未能清理；{recovery}"
            ) from save_error
        raise


def replace_profile(
    pool,
    assignments,
    fallback,
    grants,
    keys,
    validate_url,
    *,
    embedding=None,
    decision=_UNSET_DECISION,
    reasoning_intents=_UNSET_REASONING_INTENTS,
    path=None,
    profile_version=None,
    allow_insecure_http_slots=(),
    allow_insecure_http_embedding=False,
):
    """Atomically replace a saved profile, then remove its superseded secrets."""
    path = Path(path) if path is not None else default_profile_path()
    retry_pending_credential_cleanup(path=path)
    with path.open(encoding="utf-8") as stream:
        previous = json.load(stream)
    old_refs = set(_credential_refs(previous))
    version = max(profile_version or previous["version"], previous["version"])
    if version == 1:
        version = 2
    if _METADATA_TRANSLATION_ROLE in assignments:
        version = max(version, 12)
    if _COMPLEX_PROOFREAD_ROLE in assignments:
        version = max(version, 13)
    elif _KNOWLEDGE_REVIEW_ROLE in assignments:
        version = max(version, 11)
    elif _REWORK_ROLE in assignments:
        version = max(version, 10)
    if profile_version is None and _translation_context_grants_are_explicit(
        assignments,
        grants,
    ):
        version = max(version, 14)
    if reasoning_intents is _UNSET_REASONING_INTENTS:
        if previous["version"] >= 15:
            reasoning_intents = {
                role: intent
                for role, intent in previous["reasoning_intents"].items()
                if role in assignments
            }
        else:
            reasoning_intents = None
    if reasoning_intents is not None:
        version = max(version, 15)
    if decision is _UNSET_DECISION:
        decision = _decision_binding_from_profile(previous)
    requires_google_data_tier = decision is not None or (
        isinstance(embedding, dict)
        and embedding.get("protocol") == "google-genai"
    )
    if requires_google_data_tier and version < 8:
        version = 8
    if (
        isinstance(embedding, dict)
        and embedding.get("protocol") == "google-genai"
        and embedding.get("model") == "gemini-embedding-2"
        and "output_dimensionality" in embedding
        and version < 9
    ):
        version = 9

    cleanup_record = _write_credential_cleanup_record(path, old_refs)
    try:
        save_profile(
            pool,
            assignments,
            fallback,
            grants,
            keys,
            validate_url,
            embedding=embedding,
            decision=decision,
            reasoning_intents=reasoning_intents,
            path=path,
            profile_version=version,
        )
    except BaseException:
        if cleanup_record is not None:
            try:
                cleanup_record.unlink()
            except OSError:
                pass
        raise

    try:
        retry_pending_credential_cleanup(path=path)
    except CredentialStoreError as exc:
        raise CredentialStoreError(
            f"新 API 配置已保存；旧凭据清理仍未完成。{exc}"
        ) from exc
    return load_profile(
        validate_url,
        path=path,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )


def clear_profile(*, path=None):
    """Remove the saved API pool and credentials referenced by it."""
    path = Path(path) if path is not None else default_profile_path()
    backup_pattern = re.compile(
        rf"{re.escape(path.stem)}\.v[1-9]-(?:(?:roles|origin|protocol)-)?[0-9a-f]{{32}}\.backup\.json\Z"
    )
    pending_pattern = re.compile(
        rf"\.{re.escape(path.name)}\.clear-[0-9a-f]{{32}}\Z"
    )
    directory_entries = (
        tuple(path.parent.iterdir()) if path.parent.is_dir() else ()
    )
    cleanup_records = _load_credential_cleanup_records(
        path,
        directory_entries,
    )
    pending_files = sorted(
        candidate
        for candidate in directory_entries
        if candidate.is_file()
        and not candidate.is_symlink()
        and pending_pattern.fullmatch(candidate.name)
    )
    backups = sorted(
        candidate
        for candidate in directory_entries
        if candidate.is_file()
        and not candidate.is_symlink()
        and backup_pattern.fullmatch(candidate.name)
    )

    profiles = []
    if path.exists():
        with path.open(encoding="utf-8") as stream:
            profiles.append(json.load(stream))
    for pending in pending_files:
        with pending.open(encoding="utf-8") as stream:
            profiles.append(json.load(stream))
    for backup in backups:
        with backup.open(encoding="utf-8") as stream:
            profiles.append(json.load(stream))
    if not profiles and not cleanup_records:
        return False

    if path.exists():
        pending = path.with_name(f".{path.name}.clear-{uuid.uuid4().hex}")
        os.replace(path, pending)
        pending_files.append(pending)

    refs = []
    for profile in profiles:
        refs.extend(_credential_refs(profile))
    for _, cleanup_refs in cleanup_records:
        refs.extend(cleanup_refs)
    refs = list(dict.fromkeys(refs))

    failures = []
    for ref in refs:
        try:
            delete_secret(ref)
        except Exception:
            failures.append(ref)
    if failures:
        records = [
            *pending_files,
            *backups,
            *(record for record, _ in cleanup_records),
        ]
        record_names = ", ".join(record.name for record in records)
        raise CredentialStoreError(
            "API 池配置已停用；凭据清理未完成，"
            f"待处理记录为 {record_names}。"
        )
    for backup in backups:
        backup.unlink()
    for pending in pending_files:
        pending.unlink()
    for record, _ in cleanup_records:
        record.unlink()
    return True


def _credential_refs(profile):
    if not isinstance(profile, dict):
        return []
    refs = []
    for entry in profile.get("pool", {}).values():
        if isinstance(entry, dict):
            ref = entry.get("credential_ref")
            if isinstance(ref, str) and _API_TARGET.fullmatch(ref):
                refs.append(ref)
    embedding = profile.get("embedding")
    if isinstance(embedding, dict):
        ref = embedding.get("credential_ref")
        if isinstance(ref, str) and _EMBEDDING_TARGET.fullmatch(ref):
            refs.append(ref)
    decision = profile.get("decision")
    if isinstance(decision, dict):
        ref = decision.get("credential_ref")
        if isinstance(ref, str) and _DECISION_TARGET.fullmatch(ref):
            refs.append(ref)
    return refs


def _decision_binding_from_profile(profile, *, include_credential=True):
    if not isinstance(include_credential, bool):
        raise ValueError("Decision 凭据加载选项无效。")
    if (
        not isinstance(profile, dict)
        or profile.get("version")
        not in range(7, CURRENT_PROFILE_VERSION + 1)
    ):
        return None
    entry = profile.get("decision")
    if entry is None:
        return None
    if not isinstance(entry, dict):
        raise ValueError("Decision 配置无效。")
    credential_ref = entry.get("credential_ref")
    if (
        not isinstance(credential_ref, str)
        or not _DECISION_TARGET.fullmatch(credential_ref)
    ):
        raise ValueError("Decision 凭据引用无效。")
    decision = {
        key: value for key, value in entry.items() if key != "credential_ref"
    }
    decision.setdefault("google_data_tier", "unknown")
    if not include_credential:
        return decision
    try:
        stored = json.loads(read_secret(credential_ref))
    except (ValueError, TypeError, KeyError) as exc:
        raise ValueError("已保存的 Decision 凭据格式无效。") from exc
    if (
        not isinstance(stored, dict)
        or stored.get("profile_sha256") != _profile_digest(profile)
    ):
        raise ValueError("Decision 配置与凭据绑定不一致，请重新配置。")
    if not isinstance(stored.get("key"), str) or not stored["key"]:
        raise ValueError("已保存的 Decision API Key 为空。")
    decision["api_key"] = stored["key"]
    return decision


def _embedding_binding_from_profile(
    profile,
    *,
    allow_insecure_http_embedding=False,
    include_credential=True,
):
    if not isinstance(include_credential, bool):
        raise ValueError("Embedding 凭据加载选项无效。")
    if (
        not isinstance(profile, dict)
        or profile.get("version")
        not in range(2, CURRENT_PROFILE_VERSION + 1)
    ):
        return None
    entry = profile.get("embedding")
    if entry is None:
        return None
    if not isinstance(entry, dict):
        raise ValueError("Embedding 配置无效。")
    credential_ref = entry.get("credential_ref")
    if (
        not isinstance(credential_ref, str)
        or not _EMBEDDING_TARGET.fullmatch(credential_ref)
    ):
        raise ValueError("Embedding 凭据引用无效。")
    embedding = {
        key: value
        for key, value in entry.items()
        if key != "credential_ref"
    }
    if embedding.get("protocol") == "google-genai":
        embedding.setdefault("google_data_tier", "unknown")
    if allow_insecure_http_embedding:
        embedding["allow_insecure_http"] = True
    if not include_credential:
        return embedding
    try:
        stored = json.loads(read_secret(credential_ref))
    except (ValueError, TypeError, KeyError) as exc:
        raise ValueError("已保存的 Embedding 凭据格式无效。") from exc
    if (
        not isinstance(stored, dict)
        or stored.get("profile_sha256") != _profile_digest(profile)
    ):
        raise ValueError("Embedding 配置与凭据绑定不一致，请重新配置。")
    if not isinstance(stored.get("key"), str) or not stored["key"]:
        raise ValueError("已保存的 Embedding API Key 为空。")
    embedding["api_key"] = stored["key"]
    return embedding


def _unknown_model_origin():
    return {
        "model_origin_class": "unknown",
        "model_producer": "",
        "model_origin_evidence": "",
        "model_origin_verified_at": "",
    }


def clear_profile_api(
    slot,
    replacement,
    authorize_categories,
    *,
    validate_url,
    path=None,
    allow_insecure_http_slots=(),
    allow_insecure_http_embedding=False,
):
    """Remove one provider, reassign its roles, and rotate remaining references."""
    path = Path(path) if path is not None else default_profile_path()
    settings = load_profile(
        validate_url,
        path=path,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    pool, assignments, fallback, grants, keys, embedding = settings
    if slot not in pool:
        raise ValueError(f"API 标识不存在：{slot}")
    remaining = {name: value for name, value in pool.items() if name != slot}
    if not remaining:
        raise ValueError("这是最后一个 API；请使用 --clear-all。")
    affected = [role for role, assigned in assignments.items() if assigned == slot]
    if isinstance(replacement, dict):
        if set(replacement) != set(affected):
            raise ValueError("每项受影响职责都必须指定一个替代 API。")
        if any(value not in remaining for value in replacement.values()):
            raise ValueError("替代 API 必须属于剩余配置。")
    elif affected and replacement not in remaining:
        raise ValueError("必须将该 API 承担的职责改派到其他已配置 API。")
    if not affected and replacement:
        raise ValueError("该 API 未承担职责，不需要指定替代 API。")
    new_assignments = dict(assignments)
    for role in affected:
        new_assignments[role] = (
            replacement[role] if isinstance(replacement, dict) else replacement
        )
    new_fallback = "" if fallback == slot else fallback

    profile = json.loads(path.read_text(encoding="utf-8"))
    version = profile["version"]
    if {"ANNOTATION_MODEL", "INITIAL_MODEL"} <= set(assignments):
        version = max(version, 14)
    new_grants = {name: list(values) for name, values in grants.items()}
    new_grants.pop(f"pool-{slot}", None)
    needed = {}
    for role, assigned in new_assignments.items():
        categories = required_categories_for_role(role, version=version)
        needed.setdefault(assigned, set()).update(categories)
    if new_fallback:
        needed.setdefault(new_fallback, set()).update(_CATEGORIES)
    for provider, categories in needed.items():
        grant_name = f"pool-{provider}"
        existing = set(new_grants.get(grant_name, []))
        additions = categories - existing
        if additions:
            if callable(authorize_categories):
                if not authorize_categories(provider, sorted(additions)):
                    raise PermissionError("未获明确授权，API 配置未更改。")
            elif provider not in authorize_categories:
                raise PermissionError(
                    f"{provider} 需要新增授权类别：{', '.join(sorted(additions))}"
                )
        new_grants[grant_name] = sorted(categories)

    remaining_keys = {name: value for name, value in keys.items() if name != slot}
    return replace_profile(
        remaining,
        new_assignments,
        new_fallback,
        new_grants,
        remaining_keys,
        validate_url,
        embedding=embedding,
        path=path,
        profile_version=max(version, 2),
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )


def load_profile(
    validate_url,
    *,
    path=None,
    allow_insecure_http_slots=(),
    allow_insecure_http_embedding=False,
    include_unassigned_pool_credentials=True,
    load_pool_credentials=True,
    include_embedding_credential=True,
):
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    _validate(
        profile,
        validate_url,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    digest = _profile_digest(profile)
    if not isinstance(include_unassigned_pool_credentials, bool):
        raise ValueError("未分配 API 凭据加载选项无效。")
    if not isinstance(load_pool_credentials, bool):
        raise ValueError("API 池凭据加载选项无效。")
    if not isinstance(include_embedding_credential, bool):
        raise ValueError("Embedding 凭据加载选项无效。")
    credential_slots = set(profile["pool"])
    if not include_unassigned_pool_credentials:
        credential_slots = set(profile["assignments"].values())
        if profile["fallback"]:
            credential_slots.add(profile["fallback"])
    keys = {}
    if load_pool_credentials:
        for slot, entry in profile["pool"].items():
            if slot not in credential_slots:
                continue
            try:
                stored = json.loads(read_secret(entry["credential_ref"]))
            except (ValueError, TypeError) as exc:
                raise ValueError("已保存的凭据格式无效。") from exc
            if not isinstance(stored, dict) or stored.get("profile_sha256") != digest:
                raise ValueError("API 配置与凭据绑定不一致，请重新配置。")
            if not isinstance(stored.get("key"), str) or not stored["key"]:
                raise ValueError("已保存的 API Key 为空。")
            keys[slot] = stored["key"]
    embedding = None
    if (
        include_embedding_credential
        and profile["version"] >= 2
        and profile["embedding"] is not None
    ):
        entry = profile["embedding"]
        try:
            stored = json.loads(read_secret(entry["credential_ref"]))
        except (ValueError, TypeError) as exc:
            raise ValueError("已保存的嵌入凭据格式无效。") from exc
        if not isinstance(stored, dict) or stored.get("profile_sha256") != digest:
            raise ValueError("嵌入配置与凭据绑定不一致，请重新配置。")
        if not isinstance(stored.get("key"), str) or not stored["key"]:
            raise ValueError("已保存的嵌入 API Key 为空。")
        embedding = {key: value for key, value in entry.items() if key != "credential_ref"}
        if embedding.get("protocol") == "google-genai":
            embedding.setdefault("google_data_tier", "unknown")
        if allow_insecure_http_embedding:
            embedding["allow_insecure_http"] = True
        embedding["api_key"] = stored["key"]
    pool = {}
    allowed_http_slots = set(allow_insecure_http_slots)
    for slot, entry in profile["pool"].items():
        pool_entry = {"base_url": entry["base_url"], "model": entry["model"]}
        if profile["version"] >= 5:
            pool_entry.update(
                {field: entry[field] for field in _MODEL_ORIGIN_FIELDS}
            )
        pool_entry["protocol"] = entry.get(
            "protocol",
            _GENERATION_PROTOCOL,
        )
        if slot in allowed_http_slots:
            pool_entry["allow_insecure_http"] = True
        pool[slot] = pool_entry
    return (
        pool,
        profile["assignments"],
        profile["fallback"],
        profile["grants"],
        keys,
        embedding,
    )


def load_decision_binding(
    validate_url,
    *,
    path=None,
    allow_insecure_http_slots=(),
    allow_insecure_http_embedding=False,
    include_credential=True,
):
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    _validate(
        profile,
        validate_url,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    return _decision_binding_from_profile(
        profile,
        include_credential=include_credential,
    )


def load_embedding_binding(
    validate_url,
    *,
    path=None,
    allow_insecure_http_slots=(),
    allow_insecure_http_embedding=False,
    include_credential=True,
):
    """Load only the embedding credential from a saved API profile."""
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    _validate(
        profile,
        validate_url,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    return _embedding_binding_from_profile(
        profile,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
        include_credential=include_credential,
    )


def get_profile_version(*, path=None):
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    _validate(profile, lambda _: None)
    return profile["version"]


def get_profile_reasoning_intents(*, path=None):
    """Load optional role intents without reading or validating credentials."""
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    _validate(profile, lambda _: None)
    if profile["version"] < 15:
        return {}
    return dict(profile["reasoning_intents"])


def get_profile_http_consent_targets(*, path=None, active_pool_only=False):
    """Return endpoint aliases needing per-run HTTP consent, never their URLs."""
    if not isinstance(active_pool_only, bool):
        raise ValueError("API HTTP 授权范围无效。")
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    if not isinstance(profile, dict) or not isinstance(profile.get("pool"), dict):
        raise ValueError("API 池配置结构无效。")
    active_slots = None
    if active_pool_only:
        assignments = profile.get("assignments")
        fallback = profile.get("fallback")
        if not isinstance(assignments, dict) or not isinstance(fallback, str):
            raise ValueError("API 池路由配置无效。")
        active_slots = set(assignments.values())
        if fallback:
            active_slots.add(fallback)
        if any(
            not isinstance(slot, str) or slot not in profile["pool"]
            for slot in active_slots
        ):
            raise ValueError("API 池路由配置无效。")
    slots = []
    for slot, entry in profile["pool"].items():
        if active_slots is not None and slot not in active_slots:
            continue
        if not isinstance(entry, dict):
            raise ValueError("API 池条目无效。")
        if _requires_http_consent(entry.get("base_url")):
            slots.append(slot)
    embedding = profile.get("embedding")
    embedding_requires_consent = (
        isinstance(embedding, dict)
        and embedding.get("protocol") == "openai-compatible"
        and _requires_http_consent(embedding.get("base_url"))
    )
    return tuple(sorted(slots)), embedding_requires_consent


def _write_profile_backup(path, version, purpose=None):
    path = Path(path)
    suffix = f"-{purpose}" if purpose else ""
    backup_path = path.with_name(
        f"{path.stem}.v{version}{suffix}-{uuid.uuid4().hex}.backup.json"
    )
    backup_temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".api-pool-v{version}{suffix}-backup-",
            delete=False,
        ) as stream:
            backup_temporary = Path(stream.name)
            stream.write(path.read_bytes())
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(backup_temporary, backup_path)
        backup_temporary = None
    except BaseException:
        if backup_temporary is not None and backup_temporary.exists():
            backup_temporary.unlink()
        raise
    return backup_path


def _apply_model_origins(pool, embedding, origins):
    expected = set(pool)
    if embedding is not None:
        expected.add("embedding")
    if not isinstance(origins, dict) or set(origins) != expected:
        raise ValueError("模型来源分类必须覆盖所有生成和嵌入模型。")
    for slot, entry in pool.items():
        origin = origins[slot]
        if not isinstance(origin, dict) or set(origin) != _MODEL_ORIGIN_FIELDS:
            raise ValueError(f"模型 {slot} 的来源依据字段无效。")
        validate_model_origin_metadata(origin)
        entry.update(origin)
    if embedding is not None:
        origin = origins["embedding"]
        if not isinstance(origin, dict) or set(origin) != _MODEL_ORIGIN_FIELDS:
            raise ValueError("嵌入模型的来源依据字段无效。")
        validate_model_origin_metadata(origin)
        embedding.update(origin)


def upgrade_profile_roles(
    assignments,
    authorize_categories,
    validate_url,
    *,
    path=None,
    allow_insecure_http_slots=(),
    allow_insecure_http_embedding=False,
    model_origins=None,
):
    """Explicitly upgrade a legacy profile to independent generation roles."""
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    _validate(
        profile,
        validate_url,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    if profile["version"] not in (1, 2, 3):
        raise ValueError("只有 v1-v3 API 池需要职责迁移。")
    if not isinstance(assignments, dict) or set(assignments) not in (
        _V4_ROLES,
        _V4_ROLES | {_FINAL_REVIEW_ROLE},
    ):
        raise ValueError("v4 职责分配无效。")

    pool, _, fallback, old_grants, keys, embedding = load_profile(
        validate_url,
        path=path,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    if model_origins is not None:
        _apply_model_origins(pool, embedding, model_origins)
    if any(
        not isinstance(slot, str) or slot not in pool
        for slot in assignments.values()
    ):
        raise ValueError("职责引用了不存在的 API。")
    if fallback and fallback in assignments.values():
        raise ValueError("备用 API 不能同时承担主职责。")
    if _FINAL_REVIEW_ROLE in assignments and provider_model_identity(
        pool[assignments[_FINAL_REVIEW_ROLE]]
    ) in {
        provider_model_identity(pool[assignments["INITIAL_MODEL"]]),
        provider_model_identity(pool[assignments["PROOFREAD_MODEL"]]),
    }:
        raise ValueError("终审模型必须与初译模型使用不同的端点和模型。")

    needed = {}
    for role, slot in assignments.items():
        needed.setdefault(slot, set()).update(
            required_categories_for_role(role)
        )
    if fallback:
        needed.setdefault(fallback, set()).update(_CATEGORIES)

    new_grants = {}
    for slot, categories in needed.items():
        provider = f"pool-{slot}"
        existing = set(old_grants.get(provider, []))
        additions = categories - existing
        if additions:
            if callable(authorize_categories):
                authorized = authorize_categories(provider, sorted(additions))
            else:
                authorized = provider in authorize_categories
            if not authorized:
                raise PermissionError("未获明确授权，API 配置未更改。")
        new_grants[provider] = sorted(categories)

    backup_path = _write_profile_backup(path, profile["version"], "roles")
    save_profile(
        pool,
        assignments,
        fallback,
        new_grants,
        keys,
        validate_url,
        embedding=embedding,
        path=path,
        profile_version=5,
    )
    return (
        load_profile(
            validate_url,
            path=path,
            allow_insecure_http_slots=allow_insecure_http_slots,
            allow_insecure_http_embedding=allow_insecure_http_embedding,
        ),
        backup_path,
    )


def upgrade_profile_model_origins(
    origins,
    *,
    validate_url,
    path=None,
    allow_insecure_http_slots=(),
    allow_insecure_http_embedding=False,
):
    """Explicitly classify model sources in a validated v4 profile."""
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    _validate(
        profile,
        validate_url,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    if profile["version"] != 4:
        raise ValueError("只有 API 池 v4 配置需要来源分类迁移。")
    pool, assignments, fallback, grants, keys, embedding = load_profile(
        validate_url,
        path=path,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    _apply_model_origins(pool, embedding, origins)
    backup_path = _write_profile_backup(path, 4, "origin")
    save_profile(
        pool,
        assignments,
        fallback,
        grants,
        keys,
        validate_url,
        embedding=embedding,
        path=path,
        profile_version=5,
    )
    return (
        load_profile(
            validate_url,
            path=path,
            allow_insecure_http_slots=allow_insecure_http_slots,
            allow_insecure_http_embedding=allow_insecure_http_embedding,
        ),
        backup_path,
    )


def upgrade_profile_protocol(
    *,
    validate_url,
    path=None,
    allow_insecure_http_slots=(),
    allow_insecure_http_embedding=False,
):
    """Explicitly bind legacy generation entries to Chat Completions."""
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    _validate(
        profile,
        validate_url,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    if profile["version"] >= 6:
        raise ValueError("API 池已包含生成协议字段。")

    settings = load_profile(
        validate_url,
        path=path,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    pool, assignments, fallback, grants, keys, embedding = settings
    for entry in pool.values():
        entry["protocol"] = _GENERATION_PROTOCOL
        if "model_origin_class" not in entry:
            entry.update(_unknown_model_origin())
    backup_path = _write_profile_backup(path, profile["version"], "protocol")
    save_profile(
        pool,
        assignments,
        fallback,
        grants,
        keys,
        validate_url,
        embedding=embedding,
        path=path,
        profile_version=6,
    )
    return (
        load_profile(
            validate_url,
            path=path,
            allow_insecure_http_slots=allow_insecure_http_slots,
            allow_insecure_http_embedding=allow_insecure_http_embedding,
        ),
        backup_path,
    )


def migrate_v1_profile(
    validate_url,
    *,
    path=None,
    allow_insecure_http_slots=(),
    allow_insecure_http_embedding=False,
):
    """Upgrade a validated v1 profile while preserving its credentials and backup."""
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    _validate(
        profile,
        validate_url,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    if profile["version"] != 1:
        raise ValueError("只有 API 池 v1 配置需要迁移。")

    settings = load_profile(
        validate_url,
        path=path,
        allow_insecure_http_slots=allow_insecure_http_slots,
        allow_insecure_http_embedding=allow_insecure_http_embedding,
    )
    backup_path = _write_profile_backup(path, 1)

    save_profile(
        *settings[:5],
        validate_url,
        embedding=None,
        path=path,
    )
    return (
        load_profile(
            validate_url,
            path=path,
            allow_insecure_http_slots=allow_insecure_http_slots,
            allow_insecure_http_embedding=allow_insecure_http_embedding,
        ),
        backup_path,
    )
