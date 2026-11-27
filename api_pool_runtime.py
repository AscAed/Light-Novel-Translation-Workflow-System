"""Create a child-process environment from the saved API profile."""

import json
import os
from pathlib import Path

from api_pool import FALLBACK_ENV, POOL_ENV
from api_pool_store import (
    default_profile_path,
    get_profile_digest,
    get_profile_http_consent_targets,
    load_decision_binding,
    load_embedding_binding,
    load_profile_credential,
    load_profile,
)


_ROLE_ENVIRONMENT_KEYS = (
    "ANNOTATION_MODEL",
    "KNOWLEDGE_MODEL",
    "KNOWLEDGE_REVIEW_MODEL",
    "METADATA_TRANSLATION_MODEL",
    "COMPLEX_PROOFREAD_MODEL",
    "INITIAL_MODEL",
    "PROOFREAD_MODEL",
    "REWORK_MODEL",
    "REFLECTION_MODEL",
    "STYLE_MODEL",
    "FINAL_REVIEW_MODEL",
)
_POOL_KEY_PREFIX = "TRANSLATORAI_POOL_KEY_"
_EMBEDDING_CONFIG_ENV = "TRANSLATORAI_EMBEDDING_CONFIG"
_EMBEDDING_KEY_ENV = "TRANSLATORAI_EMBEDDING_KEY"
_DECISION_CONFIG_ENV = "TRANSLATORAI_DECISION_CONFIG"
_DECISION_KEY_ENV = "TRANSLATORAI_DECISION_KEY"
_PROFILE_PATH_ENV = "TRANSLATORAI_API_PROFILE_PATH"
_PROFILE_SHA256_ENV = "TRANSLATORAI_API_PROFILE_SHA256"
_PROVIDER_POLICY_ENV = "PROVIDER_DATA_POLICY"
_JYQF_FALLBACK_ENV = "ENABLE_JYQF_FALLBACK"
_GEMINI_FALLBACK_ENV = "ENABLE_GEMINI_FALLBACK"


class ProfileActivationCancelled(Exception):
    """Raised when the user declines an endpoint's per-run HTTP consent."""


def _managed_environment_keys(environment):
    keys = {
        *_ROLE_ENVIRONMENT_KEYS,
        POOL_ENV,
        FALLBACK_ENV,
        _EMBEDDING_CONFIG_ENV,
        _EMBEDDING_KEY_ENV,
        _DECISION_CONFIG_ENV,
        _DECISION_KEY_ENV,
        _PROFILE_PATH_ENV,
        _PROFILE_SHA256_ENV,
        _PROVIDER_POLICY_ENV,
        _JYQF_FALLBACK_ENV,
        _GEMINI_FALLBACK_ENV,
    }
    keys.update(
        name for name in environment if name.startswith(_POOL_KEY_PREFIX)
    )
    return keys


def build_provider_environment(
    pool,
    assignments,
    fallback,
    grants,
    keys,
    embedding=None,
    decision=None,
    *,
    base_environment=None,
    credential_profile_path=None,
    credential_profile_sha256=None,
):
    """Return an environment with profile settings overriding prior routes."""
    if (credential_profile_path is None) != (
        credential_profile_sha256 is None
    ):
        raise ValueError("API 凭据 profile 来源不完整。")
    environment = dict(os.environ if base_environment is None else base_environment)
    for name in _managed_environment_keys(environment):
        environment.pop(name, None)

    active_slots = set(assignments.values())
    if fallback:
        active_slots.add(fallback)
    safe_pool = {
        slot: {
            name: value
            for name, value in entry.items()
            if name not in {"api_key", "credential_ref"}
        }
        for slot, entry in pool.items()
        if slot in active_slots
    }
    environment[POOL_ENV] = json.dumps(safe_pool, ensure_ascii=False)
    environment[_PROVIDER_POLICY_ENV] = json.dumps(
        {
            provider: sorted(categories)
            for provider, categories in grants.items()
            if provider.startswith("pool-")
            and provider[len("pool-") :] in active_slots
        },
        ensure_ascii=False,
    )
    environment[_JYQF_FALLBACK_ENV] = "false"
    environment[_GEMINI_FALLBACK_ENV] = "false"
    environment[FALLBACK_ENV] = f"pool:{fallback}" if fallback else ""

    if embedding is not None:
        provider = embedding["provider"].lower()
        runtime_embedding = {
            name: value
            for name, value in embedding.items()
            if name not in {"api_key", "credential_ref", "grants"}
        }
        environment[_EMBEDDING_CONFIG_ENV] = json.dumps(
            runtime_embedding,
            ensure_ascii=False,
        )
        if isinstance(embedding.get("api_key"), str):
            environment[_EMBEDDING_KEY_ENV] = embedding["api_key"]
        policy = json.loads(environment[_PROVIDER_POLICY_ENV])
        policy.setdefault(provider, [])
        policy[provider] = sorted(set(policy[provider]) | {"source_text"})
        environment[_PROVIDER_POLICY_ENV] = json.dumps(
            policy,
            ensure_ascii=False,
        )

    if decision is not None:
        provider = decision["provider"].lower()
        runtime_decision = {
            name: value
            for name, value in decision.items()
            if name not in {"api_key", "credential_ref", "grants"}
        }
        environment[_DECISION_CONFIG_ENV] = json.dumps(
            runtime_decision,
            ensure_ascii=False,
        )
        if isinstance(decision.get("api_key"), str):
            environment[_DECISION_KEY_ENV] = decision["api_key"]
        policy = json.loads(environment[_PROVIDER_POLICY_ENV])
        policy.setdefault(provider, [])
        policy[provider] = sorted(
            set(policy[provider]) | {"source_text", "translation_text"}
        )
        environment[_PROVIDER_POLICY_ENV] = json.dumps(
            policy,
            ensure_ascii=False,
        )

    for slot in active_slots:
        if slot in keys:
            environment[f"{_POOL_KEY_PREFIX}{slot.upper()}"] = keys[slot]
    for role, slot in assignments.items():
        environment[role] = f"pool:{slot}"
    if credential_profile_path is not None:
        environment[_PROFILE_PATH_ENV] = str(credential_profile_path)
        environment[_PROFILE_SHA256_ENV] = credential_profile_sha256
    return environment


def load_saved_provider_environment(
    *,
    input_fn=None,
    path=None,
    base_environment=None,
    include_embedding_credentials=True,
    include_decision_credentials=True,
):
    """Load the saved profile only for an explicitly selected provider action."""
    if not isinstance(include_embedding_credentials, bool) or not isinstance(
        include_decision_credentials,
        bool,
    ):
        raise ValueError("专用 Provider 凭据加载选项无效。")
    profile_path = Path(path) if path is not None else default_profile_path()
    if not profile_path.is_file():
        return None

    initial_profile_sha256 = get_profile_digest(path=profile_path)
    ask = input_fn or input
    http_slots, embedding_requires_http_consent = (
        get_profile_http_consent_targets(path=profile_path)
    )
    consent_http_slots, _ = get_profile_http_consent_targets(
        path=profile_path,
        active_pool_only=True,
    )
    # Profile validation reads every saved route; only active routes are confirmed
    # and only assigned/fallback routes are copied into the child environment.
    allowed_http_slots = set(http_slots)
    for slot in consent_http_slots:
        answer = ask(
            f"API {slot} 使用无 TLS 的公网 HTTP；确认本次运行授权该 endpoint？"
            "输入 yes 确认 > "
        ).strip().casefold()
        if answer != "yes":
            raise ProfileActivationCancelled()

    allow_http_embedding = embedding_requires_http_consent
    if include_embedding_credentials and embedding_requires_http_consent:
        answer = ask(
            "Embedding API 使用无 TLS 的公网 HTTP；确认本次运行授权该 endpoint？"
            "输入 yes 确认 > "
        ).strip().casefold()
        if answer != "yes":
            raise ProfileActivationCancelled()

    from pipeline import validate_provider_base_url

    settings = load_profile(
        validate_provider_base_url,
        path=profile_path,
        allow_insecure_http_slots=allowed_http_slots,
        allow_insecure_http_embedding=allow_http_embedding,
        include_unassigned_pool_credentials=False,
        load_pool_credentials=False,
        include_embedding_credential=False,
    )
    if include_embedding_credentials:
        embedding = load_embedding_binding(
            validate_provider_base_url,
            path=profile_path,
            allow_insecure_http_slots=allowed_http_slots,
            allow_insecure_http_embedding=allow_http_embedding,
            include_credential=False,
        )
        settings = (*settings[:5], embedding)
    decision = (
        load_decision_binding(
            validate_provider_base_url,
            path=profile_path,
            allow_insecure_http_slots=allowed_http_slots,
            allow_insecure_http_embedding=allow_http_embedding,
            include_credential=False,
        )
        if include_decision_credentials
        else None
    )
    profile_sha256 = get_profile_digest(path=profile_path)
    if profile_sha256 != initial_profile_sha256:
        raise ValueError("API 配置在本次启动期间已更改；请重新启动操作。")
    return build_provider_environment(
        *settings,
        decision=decision,
        base_environment=base_environment,
        credential_profile_path=profile_path,
        credential_profile_sha256=profile_sha256,
    )


def load_saved_embedding_environment(
    *,
    input_fn=None,
    path=None,
    base_environment=None,
):
    """Load only the saved embedding binding and lazy credential source."""
    profile_path = Path(path) if path is not None else default_profile_path()
    if not profile_path.is_file():
        return None

    initial_profile_sha256 = get_profile_digest(path=profile_path)
    http_slots, embedding_requires_http_consent = (
        get_profile_http_consent_targets(path=profile_path)
    )
    allow_http_embedding = False
    if embedding_requires_http_consent:
        ask = input_fn or input
        answer = ask(
            "Embedding API 使用无 TLS 的公网 HTTP；确认本次运行授权该 endpoint？"
            "输入 yes 确认 > "
        ).strip().casefold()
        if answer != "yes":
            raise ProfileActivationCancelled()
        allow_http_embedding = True

    from pipeline import validate_provider_base_url

    embedding = load_embedding_binding(
        validate_provider_base_url,
        path=profile_path,
        allow_insecure_http_slots=http_slots,
        allow_insecure_http_embedding=allow_http_embedding,
        include_credential=False,
    )
    if embedding is None:
        return None

    profile_sha256 = get_profile_digest(path=profile_path)
    if profile_sha256 != initial_profile_sha256:
        raise ValueError("API 配置在本次启动期间已更改；请重新启动操作。")
    environment = dict(
        os.environ if base_environment is None else base_environment
    )
    for name in _managed_environment_keys(environment):
        environment.pop(name, None)
    provider = embedding["provider"].lower()
    runtime_embedding = {
        name: value
        for name, value in embedding.items()
        if name not in {"api_key", "credential_ref", "grants"}
    }
    environment[_EMBEDDING_CONFIG_ENV] = json.dumps(
        runtime_embedding,
        ensure_ascii=False,
    )
    environment[_PROVIDER_POLICY_ENV] = json.dumps(
        {provider: sorted(embedding["grants"])},
        ensure_ascii=False,
    )
    environment[_JYQF_FALLBACK_ENV] = "false"
    environment[_GEMINI_FALLBACK_ENV] = "false"
    environment[FALLBACK_ENV] = ""
    environment[_PROFILE_PATH_ENV] = str(profile_path)
    environment[_PROFILE_SHA256_ENV] = profile_sha256
    return environment


def load_saved_decision_environment(
    *,
    path=None,
    base_environment=None,
):
    """Load only the saved Gemini Decision binding and lazy credential source."""
    profile_path = Path(path) if path is not None else default_profile_path()
    if not profile_path.is_file():
        return None

    initial_profile_sha256 = get_profile_digest(path=profile_path)
    http_slots, allow_http_embedding = get_profile_http_consent_targets(
        path=profile_path
    )
    from pipeline import validate_provider_base_url

    decision = load_decision_binding(
        validate_provider_base_url,
        path=profile_path,
        allow_insecure_http_slots=http_slots,
        allow_insecure_http_embedding=allow_http_embedding,
        include_credential=False,
    )
    if decision is None:
        return None
    profile_sha256 = get_profile_digest(path=profile_path)
    if profile_sha256 != initial_profile_sha256:
        raise ValueError("API 配置在本次启动期间已更改；请重新启动操作。")
    return build_provider_environment(
        {},
        {},
        "",
        {},
        {},
        decision=decision,
        base_environment=base_environment,
        credential_profile_path=profile_path,
        credential_profile_sha256=profile_sha256,
    )


def activate_saved_decision_environment(*, path=None):
    """Replace inherited API routes with only the saved Decision binding."""
    environment = load_saved_decision_environment(
        path=path,
        base_environment=os.environ,
    )
    if environment is None:
        return False
    for name in _managed_environment_keys(os.environ):
        os.environ.pop(name, None)
    os.environ.update(environment)
    return True


def get_runtime_profile_credential(binding, *, slot=None, environment=None):
    """Resolve one saved credential lazily after the caller's route preflight."""
    source = os.environ if environment is None else environment
    profile_path = source.get(_PROFILE_PATH_ENV)
    profile_sha256 = source.get(_PROFILE_SHA256_ENV)
    if not profile_path or not profile_sha256:
        return None
    return load_profile_credential(
        binding,
        path=profile_path,
        expected_profile_sha256=profile_sha256,
        slot=slot,
    )


def get_runtime_pool_api_key(environment_name, *, environment=None):
    if not isinstance(environment_name, str) or not environment_name.startswith(
        _POOL_KEY_PREFIX
    ):
        return None
    slot = environment_name[len(_POOL_KEY_PREFIX) :]
    return get_runtime_profile_credential(
        "pool",
        slot=slot,
        environment=environment,
    )


def activate_provider_environment(
    pool,
    assignments,
    fallback,
    grants,
    keys,
    embedding=None,
    decision=None,
):
    """Apply profile settings to the current process for the wizard session."""
    environment = build_provider_environment(
        pool,
        assignments,
        fallback,
        grants,
        keys,
        embedding,
        decision,
        base_environment={},
    )
    for name in _managed_environment_keys(os.environ):
        os.environ.pop(name, None)
    os.environ.update(environment)
