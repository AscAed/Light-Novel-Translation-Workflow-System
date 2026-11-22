"""Persist non-secret pool settings and Windows credential references."""

import hashlib
import ipaddress
import json
import os
import re
import tempfile
import uuid
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from windows_credentials import CredentialStoreError, delete_secret, read_secret, write_secret

_SLOT = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,63}\Z")
_PROVIDER = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
_API_TARGET = re.compile(r"TranslatorAI/API/[0-9a-f]{32}\Z")
_EMBEDDING_TARGET = re.compile(r"TranslatorAI/Embedding/[0-9a-f]{32}\Z")
_LEGACY_ROLES = {"INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL"}
_FINAL_REVIEW_ROLE = "FINAL_REVIEW_MODEL"
_V4_ROLES = {
    "ANNOTATION_MODEL",
    "KNOWLEDGE_MODEL",
    "INITIAL_MODEL",
    "PROOFREAD_MODEL",
    "REFLECTION_MODEL",
    "STYLE_MODEL",
}
_CATEGORIES = {"source_text", "translation_text", "book_knowledge"}
_V1_FIELDS = {"version", "pool", "assignments", "fallback", "grants"}
_V2_FIELDS = _V1_FIELDS | {"embedding"}
_ORIGIN_CLASSES = {"domestic", "overseas", "unknown"}
_MODEL_ORIGIN_FIELDS = {
    "model_origin_class",
    "model_producer",
    "model_origin_evidence",
    "model_origin_verified_at",
}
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


def required_categories_for_role(role, *, version=4):
    if version in (1, 2, 3):
        role_categories = _LEGACY_ROLE_CATEGORIES
    elif version in (4, 5):
        role_categories = _V4_ROLE_CATEGORIES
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


def default_profile_path():
    root = os.environ.get("LOCALAPPDATA")
    if not root:
        raise ValueError("无法找到 LOCALAPPDATA，不能持久化 API 配置。")
    return Path(root) / "TranslatorAI" / "api-pool.json"


def _profile_digest(profile):
    return hashlib.sha256(
        json.dumps(
            profile,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()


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


def _validate_model_origin(entry):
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
        _validate_model_origin(embedding)
    model = embedding.get("model")
    if not isinstance(model, str) or not model or model != model.strip():
        raise ValueError("嵌入模型 ID 无效。")
    if not isinstance(embedding.get("credential_ref"), str) or not _EMBEDDING_TARGET.fullmatch(
        embedding["credential_ref"]
    ):
        raise ValueError("嵌入凭据引用无效。")
    grants = embedding.get("grants")
    if grants != ["source_text"]:
        raise ValueError("嵌入 Provider 必须且只能授权 source_text。")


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
        or version not in (1, 2, 3, 4, 5)
        or set(profile) != (_V1_FIELDS if version == 1 else _V2_FIELDS)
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
        if set(entry) != expected_entry_fields:
            raise ValueError("API 池条目无效。")
        if version >= 5:
            _validate_model_origin(entry)
        allow_insecure_http = slot in allow_insecure_http_slots
        if allow_insecure_http and not _requires_http_consent(entry["base_url"]):
            raise ValueError("仅非 loopback HTTP endpoint 需要显式授权。")
        _validate_provider_url(
            validate_url,
            entry["base_url"],
            allow_insecure_http=allow_insecure_http,
        )
        model, ref = entry["model"], entry["credential_ref"]
        if not isinstance(model, str) or not model or model != model.strip():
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
    else:
        valid_role_sets = (
            _V4_ROLES,
            _V4_ROLES | {_FINAL_REVIEW_ROLE},
        )
    if not isinstance(assignments, dict) or set(assignments) not in valid_role_sets:
        raise ValueError("职责分配无效。")
    if any(not isinstance(v, str) or v not in pool for v in assignments.values()):
        raise ValueError("职责引用了不存在的 API。")
    if version in (3, 4, 5) and _FINAL_REVIEW_ROLE in assignments:
        reviewer_identity = provider_model_identity(
            pool[assignments[_FINAL_REVIEW_ROLE]]
        )
        translator_identities = {
            provider_model_identity(pool[assignments["INITIAL_MODEL"]])
        }
        if version in (4, 5):
            translator_identities.add(
                provider_model_identity(pool[assignments["PROOFREAD_MODEL"]])
            )
        if reviewer_identity in translator_identities:
            raise ValueError(
                "终审模型必须与初译模型使用不同的端点和模型。"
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
    if version in (2, 3, 4, 5):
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


def save_profile(
    pool,
    assignments,
    fallback,
    grants,
    keys,
    validate_url,
    *,
    embedding=None,
    path=None,
):
    path = Path(path) if path is not None else default_profile_path()
    if set(keys) != set(pool) or any(not isinstance(v, str) or not v for v in keys.values()):
        raise ValueError("API Key 缺失。")
    assignment_roles = set(assignments) if isinstance(assignments, dict) else set()
    if _V4_ROLES <= assignment_roles and assignment_roles <= (
        _V4_ROLES | {_FINAL_REVIEW_ROLE}
    ):
        version = 5
    elif assignment_roles == (_LEGACY_ROLES | {_FINAL_REVIEW_ROLE}):
        version = 3
    else:
        version = 2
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
    profile = {
        "version": version,
        "pool": entries,
        "assignments": assignments,
        "fallback": fallback,
        "grants": grants,
        "embedding": embedding_entry,
    }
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
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = _profile_digest(profile)
    written_refs = []
    temporary = None
    try:
        for slot, entry in entries.items():
            write_secret(entry["credential_ref"], json.dumps(
                {"profile_sha256": digest, "key": keys[slot]}, ensure_ascii=False
            ))
            written_refs.append(entry["credential_ref"])
        if embedding_entry is not None:
            write_secret(
                embedding_entry["credential_ref"],
                json.dumps(
                    {"profile_sha256": digest, "key": embedding_key},
                    ensure_ascii=False,
                ),
            )
            written_refs.append(embedding_entry["credential_ref"])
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
            raise CredentialStoreError(
                "API 配置保存失败，且部分新建凭据未能清理；请检查 Windows 凭据管理器中的 TranslatorAI/API 与 TranslatorAI/Embedding 项。"
            ) from save_error
        raise


def clear_profile(*, path=None):
    """Remove the saved API pool and credentials referenced by it."""
    path = Path(path) if path is not None else default_profile_path()
    if not path.exists():
        return False
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    backup_pattern = re.compile(
        rf"{re.escape(path.stem)}\.v[1-5]-(?:(?:roles|origin)-)?[0-9a-f]{{32}}\.backup\.json\Z"
    )
    backups = sorted(
        candidate
        for candidate in path.parent.iterdir()
        if candidate.is_file() and backup_pattern.fullmatch(candidate.name)
    )
    refs = _credential_refs(profile)
    for backup in backups:
        with backup.open(encoding="utf-8") as stream:
            refs.extend(_credential_refs(json.load(stream)))
    refs = list(dict.fromkeys(refs))

    pending = path.with_name(f".{path.name}.clear-{uuid.uuid4().hex}")
    os.replace(path, pending)
    failures = []
    for ref in refs:
        try:
            delete_secret(ref)
        except Exception:
            failures.append(ref)
    if failures:
        raise CredentialStoreError(
            f"API 池配置已停用；凭据清理未完成，待处理记录为 {pending.name}。"
        )
    pending.unlink()
    for backup in backups:
        backup.unlink()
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
    return refs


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
    if affected and replacement not in remaining:
        raise ValueError("必须将该 API 承担的职责改派到其他已配置 API。")
    if not affected and replacement:
        raise ValueError("该 API 未承担职责，不需要指定替代 API。")
    new_assignments = dict(assignments)
    for role in affected:
        new_assignments[role] = replacement
    new_fallback = "" if fallback == slot else fallback

    profile = json.loads(path.read_text(encoding="utf-8"))
    version = profile["version"]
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
        new_grants[grant_name] = sorted(existing | categories)

    remaining_keys = {name: value for name, value in keys.items() if name != slot}
    old_refs = [
        entry["credential_ref"]
        for entry in profile["pool"].values()
    ]
    if profile.get("embedding") is not None:
        old_refs.append(profile["embedding"]["credential_ref"])
    save_profile(
        remaining,
        new_assignments,
        new_fallback,
        new_grants,
        remaining_keys,
        validate_url,
        embedding=embedding,
        path=path,
    )
    failures = []
    for ref in old_refs:
        try:
            delete_secret(ref)
        except Exception:
            failures.append(ref)
    if failures:
        raise CredentialStoreError(
            f"API {slot} 已移除并保存；部分旧凭据未能删除，共 {len(failures)} 项。"
        )


def load_profile(
    validate_url,
    *,
    path=None,
    allow_insecure_http_slots=(),
    allow_insecure_http_embedding=False,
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
    keys = {}
    for slot, entry in profile["pool"].items():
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
    if profile["version"] in (2, 3, 4, 5) and profile["embedding"] is not None:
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


def get_profile_version(*, path=None):
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    _validate(profile, lambda _: None)
    return profile["version"]


def get_profile_http_consent_targets(*, path=None):
    """Return endpoint aliases needing per-run HTTP consent, never their URLs."""
    path = Path(path) if path is not None else default_profile_path()
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    if not isinstance(profile, dict) or not isinstance(profile.get("pool"), dict):
        raise ValueError("API 池配置结构无效。")
    slots = []
    for slot, entry in profile["pool"].items():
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
        _validate_model_origin(origin)
        entry.update(origin)
    if embedding is not None:
        origin = origins["embedding"]
        if not isinstance(origin, dict) or set(origin) != _MODEL_ORIGIN_FIELDS:
            raise ValueError("嵌入模型的来源依据字段无效。")
        _validate_model_origin(origin)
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
    """Explicitly upgrade a legacy profile to independent v5 generation roles."""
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
