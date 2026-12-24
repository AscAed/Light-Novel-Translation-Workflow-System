"""Interactive API pool setup for the existing workflow."""

import getpass
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api_pool_probe import (
    ApiProbeError,
    list_models as fetch_api_models,
    test_generation as probe_generation,
    probe_gemini_decision,
    probe_gemini_embedding,
)
from api_protocols import (
    DEFAULT_GENERATION_PROTOCOL,
    GENERATION_PROTOCOL_LABELS,
    SUPPORTED_GENERATION_PROTOCOLS,
    generation_endpoint,
    models_endpoint,
)
from interactive_selector import force_line_mode, select_option
from api_pool_runtime import activate_provider_environment
from api_pool_diagnostics import (
    load_api_profile_dedicated_model_routes,
    load_api_profile_routes,
)
from api_pool_store import (
    CURRENT_PROFILE_VERSION,
    clear_profile,
    clear_profile_api,
    default_profile_path,
    get_profile_digest,
    get_profile_http_consent_targets,
    get_profile_reasoning_intents,
    get_profile_version,
    load_decision_binding,
    load_embedding_binding,
    load_profile,
    load_profile_credential,
    migrate_v1_profile,
    provider_model_identity,
    required_categories_for_role,
    replace_profile,
    retry_pending_credential_cleanup,
    save_profile,
    upgrade_profile_model_origins,
    upgrade_profile_protocol,
    upgrade_profile_roles,
    validate_model_origin_metadata,
)
from model_capability_store import (
    ModelCapabilityError,
    capability_registry_path,
    endpoint_fingerprint,
    find_capability,
    load_registry,
    native_reasoning_field,
    save_registry,
    tokenizer_match_status,
    tokenizer_metadata,
    unknown_reasoning_capability,
)
from pipeline import (
    provider_url_requires_http_consent,
    validate_provider_base_url,
)
from credential_store import CredentialStoreError
from embedding_provider import is_valid_gemini_embedding_dimensionality
from outbound_content_safety import ContentSafetyReviewRequired


ROLES = (
    ("ANNOTATION_MODEL", "上下文标注", "识别说话人、指代和上下文线索；需要日语理解与结构化 JSON"),
    ("KNOWLEDGE_MODEL", "知识抽取", "从单话或全书提取术语、人物与剧情知识；需要证据定位和结构化输出"),
    ("KNOWLEDGE_REVIEW_MODEL", "知识审核", "依据来源证据审核知识候选；需要证据核验和结构化结论"),
    ("METADATA_TRANSLATION_MODEL", "作品元数据翻译", "翻译来源目录中的作品、章节和话标题字段；当前仅允许 source_text 类别"),
    ("INITIAL_MODEL", "初译", "日中理解和忠实翻译，能够遵循指令；需要足够上下文及稳定响应"),
    ("PROOFREAD_MODEL", "忠实度校对", "对照原文和译文发现问题并输出 finding；需要较强推理和稳定结构"),
    ("REWORK_MODEL", "定向返工", "仅依据审核 finding 修订指定段落；需要严格遵循范围和格式"),
    ("REFLECTION_MODEL", "反思重译", "结合校对意见重新翻译；需要理解原文、现有译文和问题反馈"),
    ("STYLE_MODEL", "润色", "中文表达、人物语气和原意保持；需要稳定的长文本生成能力"),
)
ALL_CATEGORIES = ("source_text", "translation_text", "book_knowledge")
GENERATION_PROTOCOLS = tuple(
    (protocol, GENERATION_PROTOCOL_LABELS[protocol])
    for protocol in SUPPORTED_GENERATION_PROTOCOLS
)
_TEMP_API_SESSION_ENV = "TRANSLATORAI_TEMP_API_SESSION"
_PROFILE_CLEARED = object()
_DECISION_UNSET = object()


def _ask(prompt, default=""):
    return input(prompt).strip() or default


def _collect_model_origin(label):
    origin_class = _ask(
        f"{label}的模型生产方来源 [overseas/domestic/unknown，默认 unknown]：",
        "unknown",
    ).lower()
    if origin_class not in {"overseas", "domestic", "unknown"}:
        raise ValueError("模型来源必须是 overseas、domestic 或 unknown。")
    if origin_class == "unknown":
        return {
            "model_origin_class": "unknown",
            "model_producer": "",
            "model_origin_evidence": "",
            "model_origin_verified_at": "",
        }
    producer = _ask(f"{label}的模型生产方名称：")
    evidence = _ask(f"{label}的来源依据（不含密钥）：")
    verified_at = _ask(f"{label}来源核验日期（YYYY-MM-DD）：")
    origin = {
        "model_origin_class": origin_class,
        "model_producer": producer,
        "model_origin_evidence": evidence,
        "model_origin_verified_at": verified_at,
    }
    validate_model_origin_metadata(origin)
    return origin


def _collect_model_origins(pool, embedding=None):
    origins = {
        slot: _collect_model_origin(f"API {slot}")
        for slot in sorted(pool)
    }
    if embedding is not None:
        origins["embedding"] = _collect_model_origin(
            f"Embedding {embedding['provider']}/{embedding['model']}"
        )
    return origins


def _unknown_model_origin():
    return {
        "model_origin_class": "unknown",
        "model_producer": "",
        "model_origin_evidence": "",
        "model_origin_verified_at": "",
    }


def _persistent_profile_path():
    return (
        default_profile_path()
        if sys.platform == "win32" or sys.platform.startswith("linux")
        else None
    )


def _api_choice_options(pool, *, empty_label=None):
    options = []
    if empty_label is not None:
        options.append(("", empty_label))
    for slot in sorted(pool, key=str.casefold):
        entry = pool[slot]
        try:
            host = urlsplit(entry.get("base_url", "")).hostname or "invalid URL"
        except ValueError:
            host = "invalid URL"
        origin = entry.get("model_origin_class", "unknown")
        protocol = entry.get("protocol", "openai-compatible-chat")
        label = (
            f"{slot} | {entry.get('model', '?')} | {protocol} | "
            f"{host} | origin: {origin}"
        )
        options.append((slot, label))
    return options


def _select_api(prompt, pool, *, default=None, empty_label=None):
    return select_option(
        prompt,
        _api_choice_options(pool, empty_label=empty_label),
        default=default,
    )


def _select_generation_protocol(*, default=DEFAULT_GENERATION_PROTOCOL):
    return select_option(
        "选择文本生成协议：",
        GENERATION_PROTOCOLS,
        default=default,
    )


def _display_protocol_endpoints(base_url, protocol):
    if protocol != "google-interactions":
        return
    generation_url = generation_endpoint(base_url, protocol)
    catalog_url = models_endpoint(base_url, protocol)
    print(f"Google Interactions 生成 endpoint：{generation_url}")
    print(f"Google 模型目录 endpoint：{catalog_url}")
    if urlsplit(generation_url).path.rstrip("/").endswith("/v1/interactions"):
        print(
            "当前生成使用稳定 v1，目录使用 v1beta；部分 beta-only 模型/能力"
            "不能用于 v1。若模型需要 beta，请将 Base URL 显式设为 /v1beta；"
            "系统不会自动切换或重试。"
        )


def _reviewer_api_candidates(pool, assignments):
    primary_slots = {
        assignments.get("INITIAL_MODEL"),
        assignments.get("PROOFREAD_MODEL"),
        assignments.get("REWORK_MODEL"),
        assignments.get("COMPLEX_PROOFREAD_MODEL"),
    }
    primary_identities = {
        provider_model_identity(pool[slot])
        for slot in primary_slots
        if slot in pool
    }
    candidates = {
        slot: entry
        for slot, entry in pool.items()
        if provider_model_identity(entry) not in primary_identities
    }
    complex_slot = assignments.get("COMPLEX_PROOFREAD_MODEL")
    if complex_slot in pool:
        candidates = {
            slot: entry
            for slot, entry in candidates.items()
            if _provider_models_are_independent(entry, pool[complex_slot])
        }
    return candidates


def _provider_models_are_independent(first, second):
    first_identity = provider_model_identity(first)
    second_identity = provider_model_identity(second)
    return (
        first_identity[:-1] != second_identity[:-1]
        and first_identity[-1] != second_identity[-1]
    )


def _complex_proofread_api_candidates(pool, assignments):
    candidates = _complex_proofread_route_candidates(pool, assignments)
    return {
        slot: entry
        for slot, entry in candidates.items()
        if entry.get("model_origin_class") == "overseas"
    }


def _complex_proofread_route_candidates(pool, assignments):
    primary_entries = [
        pool[slot]
        for role in ("PROOFREAD_MODEL", "FINAL_REVIEW_MODEL")
        if (slot := assignments.get(role)) in pool
    ]
    return {
        slot: entry
        for slot, entry in pool.items()
        if all(
            _provider_models_are_independent(entry, primary)
            for primary in primary_entries
        )
    }


def _fallback_api_candidates(pool, assignments):
    assigned_slots = set(assignments.values())
    return {
        slot: entry
        for slot, entry in pool.items()
        if slot not in assigned_slots
    }


def _replacement_api_candidates(role, pool, assignments):
    if role == "FINAL_REVIEW_MODEL":
        return _reviewer_api_candidates(pool, assignments)
    if role == "COMPLEX_PROOFREAD_MODEL":
        return _complex_proofread_api_candidates(pool, assignments)
    if role in {"INITIAL_MODEL", "PROOFREAD_MODEL", "REWORK_MODEL"}:
        reviewer = assignments.get("FINAL_REVIEW_MODEL")
        if reviewer in pool:
            reviewer_identity = provider_model_identity(pool[reviewer])
            return {
                slot: entry
                for slot, entry in pool.items()
                if provider_model_identity(entry) != reviewer_identity
            }
    return dict(pool)


def _confirm_http_targets(slots, *, embedding=False):
    authorized_slots = set()
    for slot in slots:
        print(
            f"API {slot} 使用公网 HTTP；API Key 和发送/返回内容可能被网络中间方读取或修改。"
        )
        if _ask(
            "仅本次运行允许该 endpoint 使用未加密 HTTP？输入 yes："
        ).lower() != "yes":
            raise PermissionError("未授权公网 HTTP endpoint。")
        authorized_slots.add(slot)
    authorized_embedding = False
    if embedding:
        print(
            "Embedding endpoint 使用公网 HTTP；API Key 和原文可能被网络中间方读取或修改。"
        )
        if _ask(
            "仅本次运行允许该 embedding endpoint 使用未加密 HTTP？输入 yes："
        ).lower() != "yes":
            raise PermissionError("未授权公网 HTTP embedding endpoint。")
        authorized_embedding = True
    return authorized_slots, authorized_embedding


def configure():
    print(
        "API 池配置（支持 Chat Completions、Responses、Anthropic Messages 与 Gemini Interactions）"
    )
    print("最低要求：至少一个端点 URL、协议、模型 ID、可用 Key，以及对应数据类别授权。")
    print("缺少配置时无法调用知识抽取或翻译；连接与模型质量需要另行验证。")
    print("每个已接入职责：")
    for _, title, description in ROLES:
        print(f"  {title}：{description}")
    print(
        "可选复杂复核：常规校对报告 severe 时最多调用一次；"
        "需独立且来源核验为 overseas 的 API，不自动触发或回退。"
    )
    print("终审模型必须与初译及校对/返工模型使用不同的端点和模型。")
    print("显式运行 scripts/review_translation_candidate.py 可单次执行双评估终审。")
    print("显式运行 scripts/run_ai_translation_workflow.py 可执行有限返工、复审及通过后发布。")
    print("自动返工只修订审核 findings 指向的段落；真实语义质量仍须单独验收。")
    print("嵌入接口可单独选择 Gemini 或 OpenAI-compatible；默认不启用，且需单独授权 source_text。")
    print("模型上下文长度、速度、价格和质量由渠道及实际测试决定，此处不作保证。")
    pool = {}
    keys = {}
    while True:
        slot = _ask("添加 API 标识（字母开头，最多 64 字符，可含字母/数字/下划线/连字符/点号；留空结束）：")
        if not slot:
            break
        if (
            not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", slot)
            or any(existing.casefold() == slot.casefold() for existing in pool)
        ):
            print("标识无效或重复，请重新输入。")
            continue
        try:
            url = validate_provider_base_url(
                _ask("API Base URL："),
                allow_insecure_http=True,
            )
        except ValueError as exc:
            print(f"URL 无效：{exc}")
            continue
        allow_insecure_http = provider_url_requires_http_consent(url)
        if allow_insecure_http:
            print(
                "安全警告：公网 HTTP 不加密；API Key 和发送/返回内容可能被网络中间方读取或修改。"
            )
            if _ask(
                "仅本次运行允许该 endpoint 使用未加密 HTTP？输入 yes："
            ).lower() != "yes":
                raise PermissionError("未授权公网 HTTP endpoint。")
        protocol = _select_generation_protocol()
        if protocol is None:
            raise KeyboardInterrupt
        _display_protocol_endpoints(url, protocol)
        model = _ask("渠道模型 ID：")
        if not _valid_generation_model_id(model):
            print("模型 ID 无效（必须为 1 到 256 个字符且不能带首尾空格）。")
            continue
        pool[slot] = {
            "base_url": url,
            "model": model,
            "protocol": protocol,
        }
        if allow_insecure_http:
            pool[slot]["allow_insecure_http"] = True
    if not pool:
        raise ValueError("至少需要一个 API。")
    assignments = {}
    for env_name, title, _ in ROLES:
        slot = _select_api(
            f"{title}使用哪个 API：",
            pool,
        )
        if slot not in pool:
            raise ValueError(f"{title}所选 API 不存在。")
        assignments[env_name] = slot
    reviewer_slot = _select_api(
        "可选终审使用哪个独立 API：",
        _reviewer_api_candidates(pool, assignments),
        empty_label="暂不配置终审",
    )
    if reviewer_slot:
        if reviewer_slot not in pool:
            raise ValueError("终审所选 API 不存在。")
        reviewer_identity = provider_model_identity(pool[reviewer_slot])
        if reviewer_identity in {
            provider_model_identity(pool[assignments["INITIAL_MODEL"]]),
            provider_model_identity(pool[assignments["PROOFREAD_MODEL"]]),
            provider_model_identity(pool[assignments["REWORK_MODEL"]]),
        }:
            raise ValueError(
                "终审模型必须与初译及校对/返工模型使用不同的端点和模型。"
            )
        assignments["FINAL_REVIEW_MODEL"] = reviewer_slot
    complex_candidates = _complex_proofread_route_candidates(
        pool,
        assignments,
    )
    if complex_candidates and _ask(
        "是否配置可选的严重校对复杂复核 API？[y/N]："
    ).lower() in {"y", "yes"}:
        while complex_candidates:
            complex_slot = _select_api(
                "选择严重校对后使用的独立复杂复核 API：",
                complex_candidates,
                empty_label="暂不配置复杂复核",
            )
            if not complex_slot:
                break
            origin = _collect_model_origin(
                f"API {complex_slot}（复杂复核模型）"
            )
            pool[complex_slot].update(origin)
            if origin["model_origin_class"] == "overseas":
                assignments["COMPLEX_PROOFREAD_MODEL"] = complex_slot
                break
            print(
                "复杂复核会接收原文、译文和知识；仅显式核验为 overseas "
                "的模型可绑定。请另选模型或跳过。"
            )
            complex_candidates.pop(complex_slot)
    fallback = _select_api(
        "临时错误时的备用 API：",
        _fallback_api_candidates(pool, assignments),
        empty_label="不配置备用 API",
    )
    if fallback and (fallback not in pool or fallback in assignments.values()):
        raise ValueError("备用 API 必须存在且不同于所有已选择的主 API。")
    grants = {}
    used = set(assignments.values()) | ({fallback} if fallback else set())
    active_pool = {slot: pool[slot] for slot in sorted(used)}
    for entry in active_pool.values():
        for field, value in _unknown_model_origin().items():
            entry.setdefault(field, value)
    print(
        "模型来源不会根据模型 ID 或 endpoint 推断，默认保持 unknown；"
        "需要高暴露数据资格时，须按可信资料单独登记。"
    )
    for slot in sorted(used):
        categories = set()
        for role, assigned in assignments.items():
            if assigned == slot:
                categories.update(
                    required_categories_for_role(
                        role,
                        version=14,
                    )
                )
        if slot == fallback:
            categories.update(ALL_CATEGORIES)
        print(f"API {slot} 可能接收：{', '.join(sorted(categories))}。")
        if _ask("确认授权这些类别用于相应职责？输入 yes 确认：").lower() != "yes":
            raise PermissionError("未获明确授权，未启用 API 池。")
        grants[f"pool-{slot}"] = sorted(categories)
    embedding = _configure_embedding()
    for slot in sorted(used):
        key = getpass.getpass(f"API {slot} 的 Key（不显示）：")
        if not key:
            raise ValueError(f"API {slot} 的 Key 不能为空。")
        keys[slot] = key
    return active_pool, assignments, fallback, grants, keys, embedding


def _confirm_google_data_tier(purpose):
    print(
        "Google Gemini API 的数据处理方式取决于 AI Studio 项目层级；"
        "向导无法读取或核验该项目层级。"
    )
    tier = _ask(
        f"请先在 Google AI Studio 核对 {purpose} 所用项目层级（paid/free）："
    ).strip().casefold()
    if tier == "paid":
        if _ask(
            "确认该 API Key 属于已核验的付费层项目？输入 yes："
        ).strip().casefold() != "yes":
            raise PermissionError("未确认 Google Gemini 付费层，未启用该模型。")
        return "paid"
    if tier == "free":
        if _ask(
            "Google 当前说明免费层内容可能用于改进其产品；"
            f"仍授权向免费层发送 {purpose}？输入 yes："
        ).strip().casefold() != "yes":
            raise PermissionError("未授权 Google Gemini 免费层数据用途。")
        return "free_approved"
    raise ValueError("Google AI Studio 层级必须明确填写 paid 或 free。")


def _configure_embedding():
    if _ask("单独配置文本嵌入 Provider？[y/N]：").lower() not in {"y", "yes"}:
        return None
    protocol_choice = _ask(
        "嵌入协议：1) Gemini 2) OpenAI-compatible [1]：",
        "1",
    )
    if protocol_choice == "1":
        provider = "gemini"
        protocol = "google-genai"
        model = _ask("Gemini embedding 模型 ID：", "gemini-embedding-2")
        embedding = {
            "provider": provider,
            "protocol": protocol,
            "model": model,
            "google_data_tier": _confirm_google_data_tier("原文文本"),
        }
        if model == "gemini-embedding-2":
            dimension_choice = _ask(
                "Gemini Embedding 2 输出维度："
                "0) API 默认 1) 3072 2) 1536 3) 768 4) 自定义 128-3072 [0]：",
                "0",
            )
            if dimension_choice == "0":
                embedding["output_dimensionality"] = None
            elif dimension_choice in {"1", "2", "3"}:
                embedding["output_dimensionality"] = {
                    "1": 3072,
                    "2": 1536,
                    "3": 768,
                }[dimension_choice]
            elif dimension_choice == "4":
                try:
                    custom_dimensions = int(
                        _ask("输入 Gemini Embedding 2 输出维度（128-3072）：")
                    )
                except ValueError as exc:
                    raise ValueError(
                        "Gemini Embedding 2 自定义输出维度必须是 128 到 3072 的整数。"
                    ) from exc
                if not is_valid_gemini_embedding_dimensionality(
                    custom_dimensions
                ):
                    raise ValueError(
                        "Gemini Embedding 2 自定义输出维度必须是 128 到 3072 的整数。"
                    )
                embedding["output_dimensionality"] = custom_dimensions
            else:
                raise ValueError("Gemini Embedding 2 输出维度选择无效。")
            print(
                "输出维度属于向量身份；切换后旧维度向量不会用于新查询。"
                "本设置不会重建或切换 TM；请先生成候选索引、评估并审核。"
            )
            if _ask(
                "确认保存 Gemini Embedding 2 维度配置？输入 yes："
            ).strip().casefold() != "yes":
                raise PermissionError("未确认输出维度配置。")
    elif protocol_choice == "2":
        provider = _ask("嵌入 Provider ID（如 embedding）：", "embedding")
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", provider)
            or provider.lower() == "gemini"
            or provider.lower().startswith("pool-")
        ):
            raise ValueError("嵌入 Provider ID 无效。")
        protocol = "openai-compatible"
        url = validate_provider_base_url(
            _ask("嵌入 API Base URL："),
            allow_insecure_http=True,
        )
        allow_insecure_http = provider_url_requires_http_consent(url)
        if allow_insecure_http:
            print(
                "安全警告：公网 HTTP 不加密；API Key 和原文可能被网络中间方读取或修改。"
            )
            if _ask(
                "仅本次运行允许该 embedding endpoint 使用未加密 HTTP？输入 yes："
            ).lower() != "yes":
                raise PermissionError("未授权公网 HTTP embedding endpoint。")
        model = _ask("嵌入模型 ID：")
        embedding = {
            "provider": provider,
            "protocol": protocol,
            "base_url": url,
            "model": model,
        }
        if allow_insecure_http:
            embedding["allow_insecure_http"] = True
    else:
        raise ValueError("嵌入协议选择无效。")
    if not _valid_generation_model_id(model):
        raise ValueError("嵌入模型 ID 无效。")
    print(f"嵌入 Provider {provider} 将接收 source_text。")
    if _ask("确认授权该 Provider 处理原文文本？输入 yes 确认：").lower() != "yes":
        raise PermissionError("未获明确授权，未启用嵌入 Provider。")
    embedding["grants"] = ["source_text"]
    embedding.update(
        _collect_model_origin(f"Embedding {embedding['provider']}/{embedding['model']}")
    )
    embedding["api_key"] = getpass.getpass("嵌入 API Key（不显示）：")
    if not embedding["api_key"]:
        raise ValueError("嵌入 API Key 不能为空。")
    return embedding


def _configure_decision():
    print(
        "Gemini Decision 1 仅用于审核有限的翻译记忆候选；"
        "它不会生成译文或批准/发布内容。"
    )
    print(
        "保存此 binding 后，正式 RAG 会在已审核 TM 至少有 2 条候选时，"
        "检查最多 8 条候选并可能调整 top-1 few-shot 示例。"
    )
    print(
        "当前 Noul 门槛 0.8/0.15 未经本项目人工 gold set 校准；"
        "目前没有证据证明它提升翻译质量、延迟或费用。"
        "若要保留 cosine-only，请保持 D1 未绑定或在管理菜单中停用；"
        "Choice/Score 仅用于受控评测。"
    )
    print("它会接收当前原文及候选原文、译文；协议为 Google Decisions API。")
    if _ask(
        "确认授权该模型处理 source_text 与 translation_text？输入 yes："
    ).lower() != "yes":
        raise PermissionError("未获明确授权，未启用 Gemini Decision 1。")
    google_data_tier = _confirm_google_data_tier(
        "当前原文及已审核翻译记忆候选原文/译文"
    )
    decision = {
        "provider": "gemini-decision",
        "protocol": "google-decisions",
        "model": "gemini-decision-1",
        "grants": ["source_text", "translation_text"],
        "google_data_tier": google_data_tier,
    }
    decision.update(_collect_model_origin("Gemini Decision 1"))
    decision["api_key"] = getpass.getpass(
        "Gemini Decision 1 API Key（不显示）："
    )
    if not decision["api_key"]:
        raise ValueError("Gemini Decision 1 API Key 不能为空。")
    return decision


def activate(
    pool,
    assignments,
    fallback,
    grants,
    keys,
    embedding=None,
    decision=None,
    reasoning_intents=None,
    credential_profile_path=None,
    credential_profile_sha256=None,
):
    activate_provider_environment(
        pool,
        assignments,
        fallback,
        grants,
        keys,
        embedding,
        decision,
        reasoning_intents=reasoning_intents,
        credential_profile_path=credential_profile_path,
        credential_profile_sha256=credential_profile_sha256,
    )
    print("配置完成；尚未连接服务。临时错误回退最多一次，可能产生重复费用。")
    if embedding is None:
        print("未配置嵌入 Provider；TM 向量检索/生成将按授权策略关闭。")
    print("现有全书知识、章节映射审批及最终发布门禁仍需满足。")


def _upgrade_saved_profile_roles(path, settings):
    pool, old_assignments, fallback, _, _, embedding = settings
    defaults = {
        "ANNOTATION_MODEL": old_assignments["PROOFREAD_MODEL"],
        "KNOWLEDGE_MODEL": old_assignments["PROOFREAD_MODEL"],
        "INITIAL_MODEL": old_assignments["INITIAL_MODEL"],
        "PROOFREAD_MODEL": old_assignments["PROOFREAD_MODEL"],
        "REFLECTION_MODEL": old_assignments["INITIAL_MODEL"],
        "STYLE_MODEL": old_assignments["STYLE_MODEL"],
    }
    assignments = {}
    print("按旧配置的实际路由预填职责；直接回车保留默认 API。")
    for env_name, title, _ in ROLES:
        if env_name in {
            "REWORK_MODEL",
            "KNOWLEDGE_REVIEW_MODEL",
            "METADATA_TRANSLATION_MODEL",
        }:
            continue
        default = defaults[env_name]
        slot = _select_api(
            f"{title}使用哪个 API：",
            pool,
            default=default,
        )
        if slot not in pool:
            raise ValueError(f"{title}所选 API 不存在。")
        assignments[env_name] = slot

    if "FINAL_REVIEW_MODEL" in old_assignments:
        default = old_assignments["FINAL_REVIEW_MODEL"]
        reviewer = _select_api(
            "可选终审使用哪个独立 API：",
            pool,
            default=default,
            empty_label="不配置终审",
        )
        if reviewer:
            if reviewer not in pool:
                raise ValueError("终审所选 API 不存在。")
            assignments["FINAL_REVIEW_MODEL"] = reviewer

    print("新职责映射：")
    for env_name, title, _ in ROLES:
        if env_name in {
            "REWORK_MODEL",
            "KNOWLEDGE_REVIEW_MODEL",
            "METADATA_TRANSLATION_MODEL",
        }:
            continue
        print(f"  {title}：{assignments[env_name]}")
    if "FINAL_REVIEW_MODEL" in assignments:
        print(f"  终审：{assignments['FINAL_REVIEW_MODEL']}")
    if fallback:
        print(f"  临时错误备用：{fallback}")
    if _ask("确认保存职责拆分？输入 yes：").lower() != "yes":
        print("未更改已保存配置。")
        return settings, None
    model_origins = {
        slot: _unknown_model_origin()
        for slot in pool
    }
    if embedding is not None:
        model_origins["embedding"] = _unknown_model_origin()

    def authorize(provider, categories):
        print(f"{provider} 将新增接收类别：{', '.join(categories)}。")
        return _ask(
            "确认这些数据类别可交由该 API 处理？输入 yes："
        ).lower() == "yes"

    upgraded, backup_path = upgrade_profile_roles(
        assignments,
        authorize,
        validate_provider_base_url,
        path=path,
        allow_insecure_http_slots={
            slot
            for slot, entry in pool.items()
            if entry.get("allow_insecure_http") is True
        },
        allow_insecure_http_embedding=(
            embedding is not None
            and embedding.get("allow_insecure_http") is True
        ),
        model_origins=model_origins,
    )
    print(f"已升级到 API 池 v5；旧 profile 备份为 {backup_path.name}。")
    return upgraded, backup_path


def _upgrade_saved_profile_origins(path, settings):
    pool, assignments, fallback, grants, keys, embedding = settings
    origins = _collect_model_origins(pool, embedding)
    print("模型来源分类（依据由配置者填写；不会按模型名或 endpoint 推断）：")
    for slot, origin in origins.items():
        print(f"  {slot}: {origin['model_origin_class']}")
    if _ask("确认保存模型来源分类？输入 yes：").lower() != "yes":
        print("未更改已保存配置。")
        return settings, None
    upgraded, backup_path = upgrade_profile_model_origins(
        origins,
        validate_url=validate_provider_base_url,
        path=path,
        allow_insecure_http_slots={
            slot
            for slot, entry in pool.items()
            if entry.get("allow_insecure_http") is True
        },
        allow_insecure_http_embedding=(
            embedding is not None
            and embedding.get("allow_insecure_http") is True
        ),
    )
    print(f"已升级到 API 池 v5；旧 profile 备份为 {backup_path.name}。")
    return upgraded, backup_path


def _role_title(role):
    return {
        **{name: title for name, title, _ in ROLES},
        "FINAL_REVIEW_MODEL": "终审",
        "COMPLEX_PROOFREAD_MODEL": "严重校对后的复杂复核",
    }.get(role, role)


def _minimum_grants(assignments, fallback, *, version):
    if "COMPLEX_PROOFREAD_MODEL" in assignments:
        version = max(version, 13)
    elif "METADATA_TRANSLATION_MODEL" in assignments:
        version = max(version, 12)
    elif "KNOWLEDGE_REVIEW_MODEL" in assignments:
        version = max(version, 11)
    elif "REWORK_MODEL" in assignments:
        version = max(version, 10)
    if {"ANNOTATION_MODEL", "INITIAL_MODEL"} <= set(assignments):
        version = max(version, 14)
    categories_by_slot = {}
    for role, slot in assignments.items():
        categories_by_slot.setdefault(slot, set()).update(
            required_categories_for_role(role, version=version)
        )
    if fallback:
        categories_by_slot.setdefault(fallback, set()).update(ALL_CATEGORIES)
    return {
        f"pool-{slot}": sorted(categories)
        for slot, categories in categories_by_slot.items()
    }


def _save_managed_profile(
    path,
    pool,
    assignments,
    fallback,
    grants,
    keys,
    embedding,
    *,
    decision=_DECISION_UNSET,
    reasoning_intents=None,
    profile_version=None,
):
    options = {
        "embedding": embedding,
        "path": path,
        "allow_insecure_http_slots": {
            slot
            for slot, entry in pool.items()
            if entry.get("allow_insecure_http") is True
        },
        "allow_insecure_http_embedding": (
            embedding is not None
            and embedding.get("allow_insecure_http") is True
        ),
    }
    if decision is not _DECISION_UNSET:
        options["decision"] = decision
    if reasoning_intents is not None:
        options["reasoning_intents"] = reasoning_intents
    if profile_version is not None:
        options["profile_version"] = profile_version
    return replace_profile(
        pool,
        assignments,
        fallback,
        grants,
        keys,
        validate_provider_base_url,
        **options,
    )


def _confirm_gemini_service_probe(service):
    capability_text = (
        "一次请求含 Noul、Choice、Score 三类问题。"
        if service == "Decision 1"
        else "一次请求只包含一个 synthetic embedding 输入。"
    )
    print(
        f"将向 Gemini {service} endpoint 发送固定 synthetic probe；"
        f"{capability_text}不包含小说原文、译文、知识或 TM。"
    )
    print(
        "请求会携带已保存的 API Key，可能消耗配额或产生费用；"
        "不会重试、回退、保存响应正文或更改 API profile。"
    )
    return (
        _ask("现在发送一次 synthetic probe？输入 yes 确认：")
        .strip()
        .lower()
        == "yes"
    )


def _print_gemini_probe_result(service, result):
    print(f"Gemini {service} endpoint 接受了一次 synthetic probe。")
    print(f"模型：{result.response_model or '未返回'}")
    print(f"延迟：{result.latency_ms} ms")
    if service == "Decision 1":
        input_tokens = getattr(result, "prompt_tokens", None)
        print(
            "SDK 报告输入 tokens："
            f"{input_tokens if input_tokens is not None else '未返回'}"
            "（不是费用金额）"
        )
        cached_input_tokens = getattr(result, "cached_input_tokens", None)
        print(
            "SDK 可选 cached-token 字段（未列入公开契约）："
            f"{cached_input_tokens if cached_input_tokens is not None else '未返回'}"
            "（兼容性遥测，不表示缓存能力或费用金额）"
        )
    elif service == "Embedding 2":
        input_tokens = getattr(result, "prompt_tokens", None)
        print(
            "countTokens 预检输入 tokens："
            f"{input_tokens if input_tokens is not None else '未返回'}"
            "（不是费用金额）"
        )
    capabilities = getattr(result, "capabilities", ())
    if capabilities:
        print(f"已验证响应类型：{', '.join(capabilities)}")
    if result.vector_dimensions is not None:
        print(f"向量维度：{result.vector_dimensions}")


def _manage_saved_decision(path, settings):
    pool, assignments, fallback, grants, keys, embedding = settings
    with path.open(encoding="utf-8") as stream:
        profile = json.load(stream)
    current = (
        profile.get("decision")
        if profile.get("version", 0) >= 7
        else None
    )
    if current is None:
        print("当前未配置 Gemini Decision 1。")
    else:
        print(
            "当前 Gemini Decision 1："
            f"{current['model']}，来源={current.get('model_origin_class', 'unknown')}。"
        )
    actions = [
        ("configure", "配置或轮换 Decision API Key"),
        ("disable", "停用 Gemini Decision 1"),
        ("cancel", "返回 API 池管理"),
    ]
    if current is not None:
        actions.insert(1, ("probe", "测试当前 Decision API 连接"))
    action = select_option(
        "Gemini Decision 1 管理：",
        tuple(actions),
        default="configure",
    )
    if action in (None, "cancel"):
        return settings
    if action == "probe":
        if not _confirm_gemini_service_probe("Decision 1"):
            print("未发送 Gemini Decision 1 synthetic probe。")
            return settings
        try:
            binding = load_decision_binding(
                validate_provider_base_url,
                path=path,
            )
            if binding is None:
                print("Gemini Decision 1 配置已变化；未发送 probe。")
                return settings
            result = probe_gemini_decision(
                binding["api_key"],
                model_id=binding["model"],
                confirmed_fixed_probe=True,
            )
        except ApiProbeError as exc:
            print(f"Gemini Decision 1 probe 未通过（{exc.category}）：{exc}")
            return settings
        except Exception:
            print("无法读取 Gemini Decision 1 配置；未发送或完成 probe。")
            return settings
        _print_gemini_probe_result("Decision 1", result)
        print("本结果仅证明该次 synthetic 请求成功，不验证质量或后续可用性。")
        return settings
    if action == "disable":
        if current is None:
            return settings
        if _ask(
            "停用 Gemini Decision 1 并清除其向导凭据引用？输入 yes："
        ).lower() != "yes":
            print("Decision 配置未更改。")
            return settings
        saved = _save_managed_profile(
            path,
            pool,
            assignments,
            fallback,
            grants,
            keys,
            embedding,
            decision=None,
        )
        print("Gemini Decision 1 已停用；API 服务未连接。")
        return saved

    decision = _configure_decision()
    saved = _save_managed_profile(
        path,
        pool,
        assignments,
        fallback,
        grants,
        keys,
        embedding,
        decision=decision,
    )
    print("Gemini Decision 1 配置已保存；API 服务未连接。")
    return saved


def _manage_saved_embedding(path, settings):
    pool, assignments, fallback, grants, keys, embedding = settings
    if embedding is None:
        print("当前未配置独立文本嵌入 Provider。")
    else:
        print(
            "当前文本嵌入 Provider："
            f"{embedding['provider']}/{embedding['protocol']}，"
            f"模型={embedding['model']}，"
            f"来源={embedding.get('model_origin_class', 'unknown')}。"
        )
    actions = [
        ("configure", "配置或轮换嵌入 API Key"),
        ("disable", "停用文本嵌入 Provider"),
        ("cancel", "返回 API 池管理"),
    ]
    is_gemini_embedding = (
        isinstance(embedding, dict)
        and embedding.get("provider") == "gemini"
        and embedding.get("protocol") == "google-genai"
        and embedding.get("model") == "gemini-embedding-2"
    )
    if is_gemini_embedding:
        actions.insert(1, ("probe", "测试当前 Gemini Embedding 2 连接"))
    action = select_option(
        "文本嵌入 Provider 管理：",
        tuple(actions),
        default="configure",
    )
    if action in (None, "cancel"):
        return settings
    if action == "probe":
        if not _confirm_gemini_service_probe("Embedding 2"):
            print("未发送 Gemini Embedding 2 synthetic probe。")
            return settings
        try:
            binding = load_embedding_binding(
                validate_provider_base_url,
                path=path,
            )
            if (
                binding is None
                or binding.get("provider") != "gemini"
                or binding.get("protocol") != "google-genai"
                or binding.get("model") != "gemini-embedding-2"
            ):
                print("Gemini Embedding 2 配置已变化；未发送 probe。")
                return settings
            result = probe_gemini_embedding(
                binding["api_key"],
                model_id=binding["model"],
                output_dimensionality=binding.get("output_dimensionality"),
                confirmed_fixed_probe=True,
            )
        except ApiProbeError as exc:
            print(f"Gemini Embedding 2 probe 未通过（{exc.category}）：{exc}")
            return settings
        except Exception:
            print("无法读取 Gemini Embedding 2 配置；未发送或完成 probe。")
            return settings
        _print_gemini_probe_result("Embedding 2", result)
        print("本结果仅证明该次 synthetic 请求成功，不验证召回或后续可用性。")
        return settings
    if action == "disable":
        if embedding is None:
            return settings
        if _ask(
            "停用文本嵌入 Provider 并清除其向导凭据引用？输入 yes："
        ).lower() != "yes":
            print("Embedding 配置未更改。")
            return settings
        saved = _save_managed_profile(
            path,
            pool,
            assignments,
            fallback,
            grants,
            keys,
            None,
        )
        print("文本嵌入 Provider 已停用；API 服务未连接。")
        return saved

    updated_embedding = _configure_embedding()
    if updated_embedding is None:
        print("未配置新的 Embedding；现有配置未更改。")
        return settings
    saved = _save_managed_profile(
        path,
        pool,
        assignments,
        fallback,
        grants,
        keys,
        updated_embedding,
    )
    print("文本嵌入 Provider 配置已保存；API 服务未连接。")
    return saved


def _manage_saved_reasoning_intents(path, settings):
    pool, assignments, fallback, grants, keys, embedding = settings
    current = get_profile_reasoning_intents(path=path)
    updated = dict(current)
    intent_options = (
        ("unset", "不设置（使用服务默认；保持当前请求行为）"),
        ("light", "Light"),
        ("medium", "Medium"),
        ("high", "High"),
        ("extra_high", "Extra High"),
        ("cancel", "取消本次配置"),
    )
    assigned_roles = [
        role
        for role, _, _ in ROLES
        if role in assignments
    ]
    assigned_roles.extend(
        role
        for role in ("FINAL_REVIEW_MODEL", "COMPLEX_PROOFREAD_MODEL")
        if role in assignments
    )

    print(
        "推理意图是项目内部的职责级偏好，不是供应商原生参数；"
        "仅当当前实际路由与有来源的能力登记精确匹配时才会映射为原生字段；"
        "其余情况保持服务默认。此操作不会连接 Provider。"
    )
    for role in assigned_roles:
        existing = current.get(role, "unset")
        selected = select_option(
            f"{_role_title(role)}的内部推理意图：",
            intent_options,
            default=existing,
        )
        if selected in (None, "cancel"):
            print("已取消；职责推理意图未更改。")
            return settings
        if selected == "unset":
            updated.pop(role, None)
        else:
            updated[role] = selected

    if updated == current:
        print("职责推理意图未更改。")
        return settings

    print("拟保存的职责推理意图：")
    for role in assigned_roles:
        intent = updated.get(role)
        label = {
            "light": "Light",
            "medium": "Medium",
            "high": "High",
            "extra_high": "Extra High",
        }.get(intent, "未设置（服务默认）")
        print(f"  {_role_title(role)}：{label}")
    print(
        "保存会显式升级 API profile 至 v15，并按现有事务流程重新绑定"
        "配置凭据；不会连接 Provider 或发送内容。"
    )
    if _ask("确认保存职责推理意图？输入 yes：").lower() != "yes":
        print("未更改已保存配置。")
        return settings

    saved = _save_managed_profile(
        path,
        pool,
        assignments,
        fallback,
        grants,
        keys,
        embedding,
        reasoning_intents=updated,
        profile_version=15,
    )
    print(
        "职责推理意图已保存。请求仅在实际 route 的 provider、endpoint、"
        "协议和模型 ID 均精确匹配 supported 能力登记时才携带原生值；"
        "否则保持服务默认。保存操作不会连接 Provider。"
    )
    return saved


def _api_endpoint_label(entry):
    try:
        parsed = urlsplit(entry.get("base_url", ""))
        hostname = parsed.hostname
        if not hostname:
            return "无效 endpoint"
        if ":" in hostname and not hostname.startswith("["):
            hostname = f"[{hostname}]"
        port = parsed.port
        authority = f"{hostname}:{port}" if port is not None else hostname
        return f"{parsed.scheme}://{authority}"
    except ValueError:
        return "无效 endpoint"


def _valid_generation_model_id(model):
    return (
        isinstance(model, str)
        and bool(model)
        and model == model.strip()
        and len(model) <= 256
        and not any(
            ord(character) < 0x20 or ord(character) == 0x7F
            for character in model
        )
    )


def _apply_api_model_id(path, settings, slot, model):
    pool, assignments, fallback, grants, keys, embedding = settings
    if not _valid_generation_model_id(model):
        print("API 模型 ID 无效；现有配置未更改。")
        return settings
    entry = pool[slot]
    if model == entry["model"]:
        print("请求模型 ID 未变化。")
        return settings

    new_pool = {name: dict(value) for name, value in pool.items()}
    new_pool[slot].update(
        {
            "model": model,
            **_unknown_model_origin(),
        }
    )
    print(
        f"将 API {slot} 的请求模型更新为 {model}；"
        "该 endpoint 返回值不证明生产方，来源声明将重置为 unknown。"
    )
    apply_verb = "保存" if path is not None else "应用到本次配置"
    if _ask(f"确认{apply_verb}请求模型 ID？输入 yes：").lower() != "yes":
        print("未更改已保存 API 配置。")
        return settings
    if path is None:
        return (
            new_pool,
            assignments,
            fallback,
            grants,
            keys,
            embedding,
        )
    saved = _save_managed_profile(
        path,
        new_pool,
        assignments,
        fallback,
        grants,
        keys,
        embedding,
    )
    print("请求模型 ID 已保存；API 能力登记仍须按精确 model ID 单独核对。")
    return saved


def _manual_model_id_fallback(path, settings, slot, reason):
    print(f"{reason}；可以不联网手动输入模型 ID。")
    if _ask("是否改为手动输入模型 ID？[y/N]：").lower() not in {"y", "yes"}:
        print("现有 API 配置未更改。")
        return settings
    model = _ask("手动输入请求模型 ID（留空取消）：")
    if not model:
        print("已取消手动输入；现有 API 配置未更改。")
        return settings
    return _apply_api_model_id(path, settings, slot, model)


def _refresh_api_models(path, settings):
    pool, assignments, fallback, grants, keys, embedding = settings
    slot = _select_api("选择要查询模型目录的 API：", pool)
    if slot not in pool:
        return settings
    entry = pool[slot]
    protocol = entry.get("protocol", DEFAULT_GENERATION_PROTOCOL)
    catalog_path = urlsplit(
        models_endpoint(entry["base_url"], protocol)
    ).path
    print(
        f"将向 API {slot}（{GENERATION_PROTOCOL_LABELS[protocol]}，"
        f"{_api_endpoint_label(entry)}）发送 "
        f"GET {catalog_path}；认证头按所选协议发送，不发送请求正文。"
    )
    print(
        "目录内容仅代表 endpoint 的响应声明，不验证模型生产方或能力；"
        "请求可能被服务记录或计费。"
    )
    if _ask("现在查询此 endpoint？输入 yes 确认：").lower() != "yes":
        print("未发送模型目录请求。")
        return settings
    try:
        _confirm_http_targets(
            [slot]
            if provider_url_requires_http_consent(entry["base_url"])
            else []
        )
    except PermissionError:
        return _manual_model_id_fallback(
            path,
            settings,
            slot,
            "未发送模型目录请求",
        )
    try:
        catalog = fetch_api_models(
            entry["base_url"],
            keys[slot],
            protocol=protocol,
            allow_insecure_http=entry.get("allow_insecure_http") is True,
        )
    except ApiProbeError as exc:
        return _manual_model_id_fallback(
            path,
            settings,
            slot,
            f"模型目录查询失败（{exc.category}）：{exc}",
        )
    if catalog.truncated:
        print("endpoint 返回模型项超过 200 个；这里只显示前 200 个。")
    print(f"目录响应时间：{catalog.fetched_at_utc}")
    if not catalog.model_ids:
        return _manual_model_id_fallback(
            path,
            settings,
            slot,
            "endpoint 未返回可选择的模型 ID",
        )

    options = [
        (("manual", None), "手动输入模型 ID"),
        (("back", None), "返回，不更改"),
    ]
    options.extend(
        (("model", model_id), model_id)
        for model_id in catalog.model_ids
    )
    default = (
        ("model", entry["model"])
        if entry["model"] in catalog.model_ids
        else ("manual", None)
    )
    selected = select_option("选择此 API 的请求模型 ID：", options, default=default)
    if selected is None or selected[0] == "back":
        return settings
    model = (
        _ask("手动输入请求模型 ID：")
        if selected[0] == "manual"
        else selected[1]
    )
    if not model:
        print("已取消模型选择；现有 API 配置未更改。")
        return settings
    metadata_lookup = getattr(catalog, "metadata_for", None)
    metadata = metadata_lookup(model) if callable(metadata_lookup) else None
    if metadata is None:
        print("该 endpoint 未提供所选模型的能力字段；上下文/输出限制未知。")
    else:
        context_limit = metadata.context_window_tokens
        input_limit = metadata.max_input_tokens
        output_limit = metadata.max_output_tokens
        print(
            f"该 endpoint 对精确模型 ID {model!r} 的目录声明："
            f"context window={context_limit if context_limit is not None else '未知'}，"
            f"max input={input_limit if input_limit is not None else '未知'}，"
            f"max_output={output_limit if output_limit is not None else '未知'}。"
        )
        print(
            "这是 endpoint 目录响应而非上游身份认证；不会推断 tokenizer，"
            "也不会自动写入知识 route 能力登记。"
        )
    return _apply_api_model_id(path, settings, slot, model)


def _test_api_connection(path, settings):
    pool, _, _, _, keys, _ = settings
    slot = _select_api("选择要进行合成请求测试的 API：", pool)
    if slot not in pool:
        return settings
    entry = pool[slot]
    print(
        f"目标：API {slot}（"
        f"{GENERATION_PROTOCOL_LABELS[entry.get('protocol', DEFAULT_GENERATION_PROTOCOL)]}，"
        f"{_api_endpoint_label(entry)}），模型 {entry['model']}。"
    )
    print(
        "将发送一条固定合成文本：Reply with exactly: "
        "TRANSLATORAI_API_TEST_OK"
    )
    print(
        "不包含项目路径、小说原文、译文、知识或 TM；请求会携带 API Key，"
        "可能产生费用。结果只显示请求元数据，不保存响应正文；不会重试或回退。"
    )
    if _ask("现在发送一次合成请求？输入 yes 确认：").lower() != "yes":
        print("未发送合成请求。")
        return settings
    try:
        _confirm_http_targets(
            [slot]
            if provider_url_requires_http_consent(entry["base_url"])
            else []
        )
    except PermissionError:
        print("未发送合成请求；现有 API 配置未更改。")
        return settings
    try:
        result = probe_generation(
            entry["base_url"],
            keys[slot],
            entry["model"],
            protocol=entry.get("protocol", DEFAULT_GENERATION_PROTOCOL),
            allow_insecure_http=entry.get("allow_insecure_http") is True,
        )
    except ContentSafetyReviewRequired:
        print("安全门禁要求审核，未发送合成请求。")
        return settings
    except ApiProbeError as exc:
        print(f"合成请求未通过（{exc.category}）：{exc}")
        return settings

    print(
        "endpoint 已接受本次合成请求；这不证明模型身份、"
        "后续可用性、质量或授权状态。"
    )
    print(f"响应声明模型：{result.response_model or '未返回'}")
    print(f"延迟：{result.latency_ms} ms")
    print(
        "token usage："
        f"prompt={result.prompt_tokens if result.prompt_tokens is not None else '未返回'}，"
        f"completion={result.completion_tokens if result.completion_tokens is not None else '未返回'}"
    )
    print(f"request ID：{result.request_id or '未返回'}")
    return settings


def _add_saved_api(path, settings):
    pool, assignments, fallback, grants, keys, embedding = settings
    if get_profile_version(path=path) < 6:
        if _ask(
            "新增 API 需要先将 profile 显式迁移到 v6 协议字段；"
            "旧条目将继续使用 Chat Completions。继续？输入 yes："
        ).lower() != "yes":
            print("未更改已保存配置。")
            return settings
        settings, backup_path = upgrade_profile_protocol(
            validate_url=validate_provider_base_url,
            path=path,
            allow_insecure_http_slots={
                slot
                for slot, entry in pool.items()
                if entry.get("allow_insecure_http") is True
            },
            allow_insecure_http_embedding=(
                embedding is not None
                and embedding.get("allow_insecure_http") is True
            ),
        )
        print(f"已升级到 API 池 v6；旧 profile 备份为 {backup_path.name}。")
        pool, assignments, fallback, grants, keys, embedding = settings

    slot = _ask(
        "API 名称（字母开头，最多 64 字符，可含字母/数字/下划线/连字符/点号）："
    )
    if (
        not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", slot)
        or any(existing.casefold() == slot.casefold() for existing in pool)
    ):
        raise ValueError("API 名称无效或已存在。")
    url = validate_provider_base_url(
        _ask("API Base URL："),
        allow_insecure_http=True,
    )
    allow_insecure_http = provider_url_requires_http_consent(url)
    if allow_insecure_http:
        print(
            "安全警告：公网 HTTP 不加密；API Key 和发送/返回内容可能被网络中间方读取或修改。"
        )
        if _ask(
            "仅本次运行允许该 endpoint 使用未加密 HTTP？输入 yes："
        ).lower() != "yes":
            raise PermissionError("未授权公网 HTTP endpoint。")
    protocol = _select_generation_protocol()
    if protocol is None:
        print("已取消新增 API。")
        return settings
    _display_protocol_endpoints(url, protocol)
    model = _ask("API 模型 ID：")
    if not _valid_generation_model_id(model):
        raise ValueError("API 模型 ID 无效。")
    print(
        "新 API 的模型来源默认保持 unknown，不会根据模型 ID 或 Base URL 推断；"
        "需要高暴露数据资格时，可在 API 管理中按可信资料单独登记。"
    )

    new_pool = {name: dict(entry) for name, entry in pool.items()}
    new_entry = {
        "base_url": url,
        "model": model,
        "protocol": protocol,
        **_unknown_model_origin(),
    }
    if allow_insecure_http:
        new_entry["allow_insecure_http"] = True
    new_pool[slot] = new_entry

    new_assignments = {}
    for role, _, _ in ROLES:
        current_slot = assignments.get(role)
        selected = _select_api(
            f"{_role_title(role)}使用哪个 API：",
            new_pool,
            default=current_slot,
        )
        if selected not in new_pool:
            print("已取消新增 API。")
            return settings
        new_assignments[role] = selected
    if assignments.get("COMPLEX_PROOFREAD_MODEL") in new_pool:
        new_assignments["COMPLEX_PROOFREAD_MODEL"] = assignments[
            "COMPLEX_PROOFREAD_MODEL"
        ]
    reviewer_slot = _select_api(
        "可选终审使用哪个独立 API：",
        _reviewer_api_candidates(new_pool, new_assignments),
        default=assignments.get("FINAL_REVIEW_MODEL"),
        empty_label="暂不配置终审",
    )
    if reviewer_slot is None:
        print("已取消新增 API。")
        return settings
    if reviewer_slot:
        new_assignments["FINAL_REVIEW_MODEL"] = reviewer_slot
    complex_slot = _select_api(
        "可选严重校对后的复杂复核使用哪个海外 API：",
        _complex_proofread_api_candidates(new_pool, new_assignments),
        default=assignments.get("COMPLEX_PROOFREAD_MODEL"),
        empty_label="暂不配置复杂复核",
    )
    if complex_slot is None:
        print("已取消新增 API。")
        return settings
    if complex_slot:
        new_assignments["COMPLEX_PROOFREAD_MODEL"] = complex_slot
    else:
        new_assignments.pop("COMPLEX_PROOFREAD_MODEL", None)
    new_fallback = _select_api(
        "临时错误时的备用 API：",
        _fallback_api_candidates(new_pool, new_assignments),
        default=fallback,
        empty_label="不配置备用 API",
    )
    if new_fallback is None:
        print("已取消新增 API。")
        return settings
    if new_fallback and new_fallback in new_assignments.values():
        raise ValueError("备用 API 不能同时承担主职责。")
    if slot not in new_assignments.values() and new_fallback != slot:
        raise ValueError("新增 API 至少需要绑定一项职责或备用路由。")
    if "FINAL_REVIEW_MODEL" in new_assignments:
        reviewer_identity = provider_model_identity(
            new_pool[new_assignments["FINAL_REVIEW_MODEL"]]
        )
        reviewer_conflicts = {
            provider_model_identity(new_pool[new_assignments["INITIAL_MODEL"]]),
            provider_model_identity(new_pool[new_assignments["PROOFREAD_MODEL"]]),
            provider_model_identity(new_pool[new_assignments["REWORK_MODEL"]]),
        }
        if "COMPLEX_PROOFREAD_MODEL" in new_assignments:
            reviewer_conflicts.add(
                provider_model_identity(
                    new_pool[new_assignments["COMPLEX_PROOFREAD_MODEL"]]
                )
            )
        if reviewer_identity in reviewer_conflicts:
            raise ValueError("终审模型必须与初译、校对及返工模型不同。")
        if "COMPLEX_PROOFREAD_MODEL" in new_assignments and not (
            _provider_models_are_independent(
                new_pool[new_assignments["FINAL_REVIEW_MODEL"]],
                new_pool[new_assignments["COMPLEX_PROOFREAD_MODEL"]],
            )
        ):
            raise ValueError(
                "复杂校对模型必须与终审使用不同的 endpoint 和 model ID。"
            )

    new_grants = _minimum_grants(
        new_assignments,
        new_fallback,
        version=6,
    )
    for provider, categories in new_grants.items():
        additions = set(categories) - set(grants.get(provider, []))
        if additions:
            print(
                f"{provider} 将新增接收类别：{', '.join(sorted(additions))}。"
            )
            if _ask(
                "确认授权这些数据类别用于所列职责？输入 yes："
            ).lower() != "yes":
                raise PermissionError("未获明确授权，已保存配置未更改。")

    print("新的职责与授权摘要：")
    for role, assigned in new_assignments.items():
        print(f"  {_role_title(role)}：{assigned}")
    print(f"  备用：{new_fallback or '无'}")
    for provider, categories in sorted(new_grants.items()):
        print(f"  {provider}：{', '.join(categories)}")
    if _ask("确认保存 API 配置？输入 yes：").lower() != "yes":
        print("未更改已保存配置。")
        return settings

    key = getpass.getpass(f"API {slot} 的 Key（不显示）：")
    if not key:
        raise ValueError("API Key 不能为空。")
    new_keys = dict(keys)
    new_keys[slot] = key
    saved = _save_managed_profile(
        path,
        new_pool,
        new_assignments,
        new_fallback,
        new_grants,
        new_keys,
        embedding,
    )
    print("API 已保存；连接和模型能力尚未验证。")
    return saved


def _edit_saved_api(path, settings):
    pool, assignments, fallback, grants, keys, embedding = settings
    slot = _select_api("选择要编辑的 API：", pool)
    if slot not in pool:
        return settings
    old_entry = pool[slot]
    url = validate_provider_base_url(
        _ask("API Base URL：", old_entry["base_url"]),
        allow_insecure_http=True,
    )
    allow_insecure_http = provider_url_requires_http_consent(url)
    if allow_insecure_http and (
        url != old_entry["base_url"]
        or old_entry.get("allow_insecure_http") is not True
    ):
        print(
            "安全警告：公网 HTTP 不加密；API Key 和发送/返回内容可能被网络中间方读取或修改。"
        )
        if _ask(
            "仅本次运行允许该 endpoint 使用未加密 HTTP？输入 yes："
        ).lower() != "yes":
            raise PermissionError("未授权公网 HTTP endpoint。")
    protocol = _select_generation_protocol(
        default=old_entry.get(
            "protocol",
            DEFAULT_GENERATION_PROTOCOL,
        ),
    )
    if protocol is None:
        print("已取消编辑 API；现有配置未更改。")
        return settings
    _display_protocol_endpoints(url, protocol)
    model = _ask("API 模型 ID：", old_entry["model"])
    if not _valid_generation_model_id(model):
        raise ValueError("API 模型 ID 无效。")
    endpoint_changed = url != old_entry["base_url"]
    new_entry = dict(old_entry)
    new_entry.update(
        {
            "base_url": url,
            "model": model,
            "protocol": protocol,
        }
    )
    new_entry.pop("allow_insecure_http", None)
    if allow_insecure_http:
        new_entry["allow_insecure_http"] = True
    model_identity_changed = (url, model) != (
        old_entry["base_url"],
        old_entry["model"],
    )
    if model_identity_changed:
        new_entry.update(_unknown_model_origin())
    if new_entry == old_entry:
        print("API 配置未变化。")
        return settings
    new_grants = dict(grants)
    new_keys = dict(keys)
    if endpoint_changed:
        provider = f"pool-{slot}"
        required_grants = _minimum_grants(
            assignments,
            fallback,
            version=6,
        )
        categories = required_grants.get(provider, [])
        if categories:
            print(
                f"Base URL 已更改；新 endpoint 将作为新的数据接收方。"
                f"该 endpoint 可能接收：{', '.join(categories)}。"
            )
            if _ask(
                "确认授权新 endpoint 接收这些数据类别？输入 yes："
            ).lower() != "yes":
                print("未更改已保存配置。")
                return settings
            new_grants[provider] = categories

        if _ask("是否为新 endpoint 输入新的 API Key？[y/N]：").lower() in {
            "y",
            "yes",
        }:
            key = getpass.getpass(f"API {slot} 的新 Key（不显示）：")
            if not key:
                raise ValueError("API Key 不能为空。")
            new_keys[slot] = key
        elif _ask(
            "确认将已保存的 API Key 用于新的 Base URL？输入 yes："
        ).lower() != "yes":
            print("未更改已保存配置。")
            return settings
    old_protocol = old_entry.get(
        "protocol",
        DEFAULT_GENERATION_PROTOCOL,
    )
    print(
        f"将更新 API {slot}：协议 "
        f"{GENERATION_PROTOCOL_LABELS[old_protocol]} -> "
        f"{GENERATION_PROTOCOL_LABELS[protocol]}；"
        f"endpoint={'变更' if endpoint_changed else '保持'}，"
        f"模型 ID={'变更' if model != old_entry['model'] else '保持'}；"
        f"模型来源{'重置为 unknown' if model_identity_changed else '保持'}。"
    )
    if _ask("确认保存修改？输入 yes：").lower() != "yes":
        print("未更改已保存配置。")
        return settings
    new_pool = {name: dict(entry) for name, entry in pool.items()}
    new_pool[slot] = new_entry
    saved = _save_managed_profile(
        path,
        new_pool,
        assignments,
        fallback,
        new_grants,
        new_keys,
        embedding,
    )
    print("API 已更新；连接和模型能力尚未验证。")
    return saved


def _edit_saved_api_origin(path, settings):
    pool, assignments, fallback, grants, keys, embedding = settings
    slot = _select_api("选择要登记来源证据的 API：", pool)
    if slot not in pool:
        return settings

    entry = pool[slot]
    print(
        f"API {slot} / {entry['model']} 的来源须依据可信资料填写；"
        "不会根据模型 ID 或 Base URL 推断。来源声明会影响高暴露请求资格。"
    )
    origin = _collect_model_origin(f"API {slot} / {entry['model']}")
    current = {
        field: entry.get(field, "")
        for field in _unknown_model_origin()
    }
    if origin == current:
        print("模型来源信息未变化。")
        return settings

    print(
        f"将 API {slot} 的模型来源更新为 {origin['model_origin_class']}；"
        "该声明由配置者提供，系统不会独立验证其真实性。"
    )
    if _ask("确认保存模型来源信息？输入 yes：").lower() != "yes":
        print("未更改已保存配置。")
        return settings

    new_pool = {name: dict(value) for name, value in pool.items()}
    new_pool[slot].update(origin)
    saved = _save_managed_profile(
        path,
        new_pool,
        assignments,
        fallback,
        grants,
        keys,
        embedding,
    )
    print("模型来源信息已更新；连接和模型能力仍未验证。")
    return saved


def _rotate_saved_api_key(path, settings):
    pool, assignments, fallback, grants, keys, embedding = settings
    slot = _select_api("选择要轮换 Key 的 API：", pool)
    if slot not in pool:
        return settings
    if _ask(f"为 API {slot} 替换已保存的 Key？输入 yes：").lower() != "yes":
        print("未更改已保存配置。")
        return settings
    key = getpass.getpass(f"API {slot} 的新 Key（不显示）：")
    if not key:
        raise ValueError("API Key 不能为空。")
    new_keys = dict(keys)
    new_keys[slot] = key
    saved = _save_managed_profile(
        path,
        pool,
        assignments,
        fallback,
        grants,
        new_keys,
        embedding,
    )
    print(f"API {slot} 的 Key 已轮换；旧凭据引用已清理。")
    return saved


def _remove_saved_api(path, settings):
    pool, assignments, fallback, grants, keys, embedding = settings
    slot = _select_api("选择要移除的 API：", pool)
    if slot not in pool:
        return settings
    remaining = {name: value for name, value in pool.items() if name != slot}
    if not remaining:
        raise ValueError("不能移除最后一个 API；请使用 --clear-all。")
    replacements = {}
    new_assignments = dict(assignments)
    affected = [
        role for role, _, _ in ROLES
        if assignments.get(role) == slot
    ]
    if assignments.get("FINAL_REVIEW_MODEL") == slot:
        affected.append("FINAL_REVIEW_MODEL")
    if assignments.get("COMPLEX_PROOFREAD_MODEL") == slot:
        affected.append("COMPLEX_PROOFREAD_MODEL")
    for role in affected:
        candidates = _replacement_api_candidates(
            role,
            remaining,
            new_assignments,
        )
        if not candidates:
            print("没有满足终审独立性约束的替代 API，已取消移除。")
            return settings
        default = new_assignments.get(role)
        if default not in candidates:
            default = next(iter(candidates))
        selected = _select_api(
            f"移除后，{_role_title(role)}改用哪个 API？",
            candidates,
            default=default,
        )
        if selected not in candidates:
            print("已取消移除 API。")
            return settings
        replacements[role] = selected
        new_assignments[role] = selected
    print("移除摘要：")
    for role, assigned in assignments.items():
        print(
            f"  {_role_title(role)}："
            f"{replacements.get(role, assigned)}"
        )
    if fallback == slot:
        print("  备用路由：移除后清除")
    if _ask("确认移除 API 并保存职责变更？输入 yes：").lower() != "yes":
        print("未更改已保存配置。")
        return settings

    def authorize(provider, categories):
        print(f"{provider} 将新增接收类别：{', '.join(categories)}。")
        return _ask(
            "确认授权这些数据类别用于相应职责？输入 yes："
        ).lower() == "yes"

    clear_profile_api(
        slot,
        replacements,
        authorize,
        validate_url=validate_provider_base_url,
        path=path,
        allow_insecure_http_slots={
            name
            for name, entry in pool.items()
            if entry.get("allow_insecure_http") is True
        },
        allow_insecure_http_embedding=(
            embedding is not None
            and embedding.get("allow_insecure_http") is True
        ),
    )
    new_http_slots = {
        name
        for name, entry in remaining.items()
        if entry.get("allow_insecure_http") is True
    }
    return load_profile(
        validate_provider_base_url,
        path=path,
        allow_insecure_http_slots=new_http_slots,
        allow_insecure_http_embedding=(
            embedding is not None
            and embedding.get("allow_insecure_http") is True
        ),
    )


def _reassign_saved_api_roles(path, settings):
    pool, assignments, fallback, grants, keys, embedding = settings
    if Path(path).is_file() and get_profile_version(path=path) < 6:
        print("请先将 API profile 显式升级到 v6 协议字段，再配置独立返工职责。")
        return settings
    new_assignments = {}
    for role, title, _ in ROLES:
        selected = _select_api(
            f"{title}使用哪个 API：",
            pool,
            default=assignments.get(role),
        )
        if selected not in pool:
            print("已取消职责重分配；现有配置未更改。")
            return settings
        new_assignments[role] = selected
    if assignments.get("COMPLEX_PROOFREAD_MODEL") in pool:
        new_assignments["COMPLEX_PROOFREAD_MODEL"] = assignments[
            "COMPLEX_PROOFREAD_MODEL"
        ]

    reviewer = _select_api(
        "可选终审使用哪个独立 API：",
        _reviewer_api_candidates(pool, new_assignments),
        default=assignments.get("FINAL_REVIEW_MODEL"),
        empty_label="暂不配置终审",
    )
    if reviewer is None:
        print("已取消职责重分配；现有配置未更改。")
        return settings
    if reviewer:
        new_assignments["FINAL_REVIEW_MODEL"] = reviewer
    complex_slot = _select_api(
        "可选严重校对后的复杂复核使用哪个海外 API：",
        _complex_proofread_api_candidates(pool, new_assignments),
        default=assignments.get("COMPLEX_PROOFREAD_MODEL"),
        empty_label="暂不配置复杂复核",
    )
    if complex_slot is None:
        print("已取消职责重分配；现有配置未更改。")
        return settings
    if complex_slot:
        new_assignments["COMPLEX_PROOFREAD_MODEL"] = complex_slot
    else:
        new_assignments.pop("COMPLEX_PROOFREAD_MODEL", None)

    if reviewer:
        reviewer_identity = provider_model_identity(pool[reviewer])
        reviewer_conflicts = {
            provider_model_identity(pool[new_assignments["INITIAL_MODEL"]]),
            provider_model_identity(pool[new_assignments["PROOFREAD_MODEL"]]),
            provider_model_identity(pool[new_assignments["REWORK_MODEL"]]),
        }
        if "COMPLEX_PROOFREAD_MODEL" in new_assignments:
            reviewer_conflicts.add(
                provider_model_identity(
                    pool[new_assignments["COMPLEX_PROOFREAD_MODEL"]]
                )
            )
        if reviewer_identity in reviewer_conflicts:
            raise ValueError(
                "终审模型必须与初译、校对及返工模型使用不同的端点和模型。"
            )
        if "COMPLEX_PROOFREAD_MODEL" in new_assignments and not (
            _provider_models_are_independent(
                pool[reviewer],
                pool[new_assignments["COMPLEX_PROOFREAD_MODEL"]],
            )
        ):
            raise ValueError(
                "复杂校对模型必须与终审使用不同的 endpoint 和 model ID。"
            )

    new_fallback = _select_api(
        "临时错误时的备用 API：",
        _fallback_api_candidates(pool, new_assignments),
        default=fallback,
        empty_label="不配置备用 API",
    )
    if new_fallback is None:
        print("已取消职责重分配；现有配置未更改。")
        return settings
    if new_fallback and new_fallback in new_assignments.values():
        raise ValueError("备用 API 必须不同于所有已选择的主 API。")

    new_grants = _minimum_grants(
        new_assignments,
        new_fallback,
        version=6,
    )
    for provider, categories in new_grants.items():
        additions = set(categories) - set(grants.get(provider, []))
        if additions:
            print(
                f"{provider} 将新增接收类别：{', '.join(sorted(additions))}。"
            )
            if _ask(
                "确认授权这些数据类别用于所列职责？输入 yes："
            ).lower() != "yes":
                print("未更改已保存配置。")
                return settings

    print("新的职责与授权摘要：")
    for role, assigned in new_assignments.items():
        print(f"  {_role_title(role)}：{assigned}")
    print(f"  备用：{new_fallback or '无'}")
    for provider, categories in sorted(new_grants.items()):
        print(f"  {provider}：{', '.join(categories)}")
    if _ask("确认保存职责与回退调整？输入 yes：").lower() != "yes":
        print("未更改已保存配置。")
        return settings

    saved = _save_managed_profile(
        path,
        pool,
        new_assignments,
        new_fallback,
        new_grants,
        keys,
        embedding,
    )
    print("职责与回退配置已更新；endpoint 和模型能力仍未验证。")
    return saved


def _clear_saved_api_pool(path, settings):
    confirmation = _ask(
        "将清除向导管理的 API profile、迁移备份、待清理记录及其引用凭据；"
        "非秘密模型能力登记及其他系统凭据保留。输入 CLEAR 确认："
    )
    if confirmation != "CLEAR":
        print("未清除 API 池；现有配置未更改。")
        return settings
    if clear_profile(path=path):
        print("已清除向导管理的 API 池及其引用凭据；本次配置已结束。")
    else:
        print("未发现已保存的 API 池；本次配置已结束。")
    return _PROFILE_CLEARED


def _optional_capability_limit(input_fn, label, current):
    current_text = str(current) if current is not None else "unknown"
    value = input_fn(
        f"{label}（当前 {current_text}；留空保留，输入 - 清除）> "
    ).strip()
    if not value:
        return current
    if value == "-":
        return None
    if not value.isascii() or not value.isdecimal():
        raise ValueError("模型能力限制必须是正整数。")
    parsed = int(value)
    if not 1 <= parsed <= 1_000_000_000:
        raise ValueError("模型能力限制必须是 1 至 1000000000。")
    return parsed


def _capability_record_v5(record):
    sources = record.get("field_sources", {})
    legacy_source = None
    if record["source_kind"] != "unknown":
        legacy_source = {
            "kind": record["source_kind"],
            "reference": record["source_reference"],
            "checked_at": record["source_checked_at"],
        }
    return {
        **record,
        "official_model_id": record.get("official_model_id", ""),
        "max_input_tokens": record.get("max_input_tokens"),
        "tokenizer_source_model_id": record.get(
            "tokenizer_source_model_id", ""
        ),
        "tokenizer_compatibility": record.get(
            "tokenizer_compatibility",
            "legacy_unverified" if record["tokenizer_path"] else "unknown",
        ),
        "tokenizer_artifact_id": record.get("tokenizer_artifact_id", ""),
        "field_sources": {
            "tokenizer": sources.get(
                "tokenizer",
                legacy_source if record["tokenizer_path"] else None,
            ),
            "context_window_tokens": sources.get(
                "context_window_tokens",
                legacy_source if record["context_window_tokens"] is not None else None,
            ),
            "max_input_tokens": sources.get(
                "max_input_tokens",
                legacy_source if record.get("max_input_tokens") is not None else None,
            ),
            "max_output_tokens": sources.get(
                "max_output_tokens",
                legacy_source if record["max_output_tokens"] is not None else None,
            ),
        },
    }


def _collect_reasoning_capability(protocol, existing, source_kind):
    existing = existing or unknown_reasoning_capability()
    status = select_option(
        "该 endpoint/model 的原生推理能力",
        (
            ("unknown", "未知（不发送推理参数）"),
            ("supported", "支持已登记的原生推理参数"),
            ("unsupported", "明确不支持（有证据）"),
        ),
        default=existing["status"],
    )
    if status is None:
        return None
    if status == "unknown":
        return unknown_reasoning_capability()

    if source_kind == "unknown":
        print(
            "推理能力声明需要先登记该 endpoint/model 的资料类型、引用和核对日期；"
            "本次未保存。"
        )
        return None
    evidence_level = select_option(
        "推理能力证据等级（由配置者声明，系统不认证）",
        (
            ("owner_declared", "配置者声明"),
            ("documentation", "文档明确记载"),
            ("local_contract_test", "本地协议契约测试"),
            ("endpoint_test", "真实 endpoint 测试"),
        ),
        default=(
            existing["evidence_level"]
            if existing["evidence_level"] != "unknown"
            else "owner_declared"
        ),
    )
    if evidence_level is None:
        return None

    intent_values = {
        intent: None
        for intent in ("light", "medium", "high", "extra_high")
    }
    native_field = ""
    if status == "supported":
        native_field = native_reasoning_field(protocol)
        if not native_field:
            raise ValueError("所选生成协议没有已定义的推理字段。")
        print(
            f"原生字段：{native_field}。各职责意图是内部策略；"
            "请仅填写该 endpoint/model 已证实接受的值。"
        )
        previous_values = existing["intent_values"]
        for intent, label in (
            ("light", "Light"),
            ("medium", "Medium"),
            ("high", "High"),
            ("extra_high", "Extra High"),
        ):
            previous = previous_values.get(intent) or ""
            value = input(
                f"{label} 原生值（留空保留，输入 - 表示不映射）"
                f" [{previous}] > "
            ).strip()
            if value == "-":
                intent_values[intent] = None
            else:
                intent_values[intent] = value or previous or None
        if not any(value is not None for value in intent_values.values()):
            raise ValueError("支持状态至少需要一个已证实的原生意图映射。")

    return {
        "status": status,
        "native_field": native_field,
        "intent_values": intent_values,
        "evidence_level": evidence_level,
    }


def _catalog_field_coverage_groups(model):
    from official_model_catalog import (
        catalog_field_coverage_summary,
        catalog_unknown_field_coverage,
    )

    coverage_model = model
    if not isinstance(model.get("field_coverage"), dict):
        coverage_model = {
            "field_coverage": catalog_unknown_field_coverage(
                model.get("model_kind")
            )
        }
    return catalog_field_coverage_summary(coverage_model)


def _print_catalog_field_coverage(model, indent=""):
    labels = (
        ("parsed", "已解析"),
        ("source-only", "仅保留原文"),
        ("not-published", "官方明确未发布"),
        ("unknown", "未知"),
    )
    groups = _catalog_field_coverage_groups(model)
    print(f"{indent}字段覆盖：")
    for status, label in labels:
        fields = groups.get(status, [])
        if fields:
            print(f"{indent}  {label}: {', '.join(fields)}")


def _print_catalog_pricing(model, indent="", *, max_rows=24):
    tables = model.get("pricing", [])
    if not tables:
        print(
            f"{indent}官方定价原文已缓存；当前价格字段仍为 source-only/unknown。"
        )
        return
    print(f"{indent}结构化官方价目表：")
    displayed = 0
    total = sum(len(table.get("rows", [])) for table in tables)
    for table in tables:
        columns = table["columns"]
        for row in table["rows"]:
            if displayed >= max_rows:
                break
            if len(columns) != len(row):
                continue
            if columns[0].casefold() == "feature":
                label = row[0]
                values = zip(columns[1:], row[1:])
            else:
                model_column = next(
                    (
                        index
                        for index, column in enumerate(columns)
                        if column.casefold() == "model"
                    ),
                    None,
                )
                label = ""
                values = (
                    (column, value)
                    for index, (column, value) in enumerate(zip(columns, row))
                    if index != model_column
                )
            rates = "; ".join(
                f"{column}={value}"
                for column, value in values
                if value
            )
            if rates:
                prefix = f"{table['schedule']} | "
                if label:
                    prefix += f"{label}: "
                print(f"{indent}  {prefix}{rates}")
                displayed += 1
    if total > displayed:
        print(f"{indent}  其余 {total - displayed} 条价格记录已保留在登记数据中。")
    print(
        f"{indent}以上是官方公开价目表；不证明中转渠道价格、账单或账户适用层级。"
    )


def _manage_dedicated_public_model_binding(path, route):
    from official_model_catalog import (
        OfficialModelCatalogError,
        catalog_missing_fields,
        describe_match,
        load_catalog_cache,
        match_catalog_model,
        refresh_catalog,
    )
    from public_model_binding_store import (
        PublicModelBindingError,
        build_public_model_binding,
        find_public_model_binding,
        load_public_model_bindings,
        public_model_bindings_path,
        remove_public_model_binding,
        save_public_model_binding,
        write_public_model_bindings,
    )

    try:
        registry_path = public_model_bindings_path(path)
        records = load_public_model_bindings(registry_path)
        existing = find_public_model_binding(records, route)
    except PublicModelBindingError as exc:
        print(f"公开模型绑定登记不可用（{exc}）；未修改任何文件。")
        return

    if existing is not None:
        model = existing["model"]
        print(
            f"当前公开模型：{existing['official_provider']}/"
            f"{existing['official_model_id']}；"
            f"详情来源={existing['source']['url']}。"
        )
        print(
            f"已登记类型={model['model_kind']}；"
            f"context={model['context_window_tokens'] or 'unknown'}；"
            f"max_input={model['max_input_tokens'] or 'unknown'}；"
            f"max_output={model['max_output_tokens'] if model['max_output_tokens'] is not None else 'unknown'}；"
            f"lifecycle={model['lifecycle']}。"
        )
        print(
            f"输入模态={', '.join(model['input_modalities']) or 'unknown'}；"
            f"输出模态={', '.join(model['output_modalities']) or 'unknown'}；"
            f"endpoints={', '.join(model['supported_endpoints']) or 'unknown'}；"
            f"features={', '.join(model['supported_features']) or 'unknown'}。"
        )
        if route["route_id"] == "embedding":
            print(
                f"输出维度={model['output_dimension_min'] or 'unknown'}-"
                f"{model['output_dimension_max'] or 'unknown'}；"
                f"默认/推荐={', '.join(map(str, model['output_dimension_recommended'])) or 'unknown'}。"
            )
            if model.get("capability_status") == "conflicting_default":
                print(
                    "官方能力页的默认维度与示例响应维度不一致；"
                    "默认值保留在来源原文，不作为登记值。"
                )
        _print_catalog_field_coverage(
            {"field_coverage": existing["field_coverage"]},
            indent="  ",
        )
        print(
            f"来源抓取时间={existing['source']['fetched_at']}；"
            f"SHA-256={existing['source']['sha256']}。"
        )

    options = [
        ("refresh", "刷新官方公开资料并自动匹配"),
        ("cache", "使用本机公开资料缓存"),
    ]
    if existing is not None:
        options.append(("remove", "移除当前 route 的公开模型登记"))
    options.append(("back", "返回上级菜单"))
    action = select_option(
        "专用模型公开信息登记（仅访问官方公开文档，不读取 API Key）：",
        tuple(options),
        default="refresh",
    )
    if action == "remove" and existing is not None:
        if _ask(
            "仅移除该专用 route 的公开模型信息，不改 API profile 或凭据。"
            "确认？输入 yes："
        ).lower() == "yes":
            updated, removed = remove_public_model_binding(records, route)
            if removed:
                write_public_model_bindings(registry_path, updated)
                print("专用 route 的公开模型登记已移除；API profile 和凭据未更改。")
        return
    if action not in {"refresh", "cache"}:
        return

    try:
        catalog = (
            refresh_catalog(path, route["model"])
            if action == "refresh"
            else load_catalog_cache(path)
        )
    except OfficialModelCatalogError as exc:
        print(f"官方公开目录不可用（{exc}）。")
        catalog = None
        if action == "refresh" and _ask(
            "是否改用上次成功抓取的公开目录缓存？输入 yes："
        ).lower() == "yes":
            try:
                catalog = load_catalog_cache(path)
            except OfficialModelCatalogError as cache_error:
                print(f"本机公开目录缓存不可用（{cache_error}）。")
    if catalog is None:
        print("没有可用的公开目录缓存；未更改模型登记。")
        return

    match_result = match_catalog_model(route["model"], catalog["models"])
    basis, match = describe_match(match_result, route["model"])
    if match is None:
        print(
            f"官方目录未找到与请求 ID {route['model']} 精确对应的模型；"
            "不会按名称或近似拼写猜测。"
        )
        return
    model = match["model"]
    expected_kind = route["route_id"]
    print(
        f"公开模型：{model['display_name']} "
        f"({model['provider']}/{model['model_id']})；"
        f"route 类型={expected_kind}，模型类型={model['model_kind']}。"
    )
    print(f"匹配依据：{match['basis']}；请求 ID：{route['model']}。")
    print(f"官方详情来源：{model.get('source_document_url') or model['source_url']}")
    print(
        f"详情抓取时间：{model.get('source_document_fetched_at', 'unknown')}；"
        f"目录刷新时间：{catalog['refreshed_at']}。"
    )
    for source_document in model.get("source_documents", []):
        kind = {
            "index": "模型目录",
            "detail": "模型详情",
            "pricing": "官方定价",
            "capability": "官方能力说明",
        }.get(source_document["kind"], source_document["kind"])
        print(
            f"已缓存{kind}资料：{source_document['url']}；"
            f"抓取时间={source_document['fetched_at']}；"
            f"SHA-256={source_document['sha256']}。"
        )
    if any(
        source_document["kind"] == "pricing"
        for source_document in model.get("source_documents", [])
    ):
        _print_catalog_pricing(model)
    print(
        f"公开字段：context={model['context_window_tokens'] or 'unknown'}；"
        f"max_input={model['max_input_tokens'] or 'unknown'}；"
        f"max_output={model['max_output_tokens'] if model['max_output_tokens'] is not None else 'unknown'}；"
        f"input={', '.join(model['input_modalities']) or 'unknown'}；"
        f"output={', '.join(model['output_modalities']) or 'unknown'}。"
    )
    if expected_kind == "embedding":
        dimension = (
            f"{model['output_dimension_min'] or 'unknown'}-"
            f"{model['output_dimension_max'] or 'unknown'}"
        )
        print(
            f"Embedding 输出维度={dimension}；"
            f"默认/推荐={', '.join(map(str, model['output_dimension_recommended'])) or 'unknown'}。"
        )
        if model.get("capability_status") == "conflicting_default":
            print(
                "官方能力页的默认维度与示例响应维度不一致；"
                "默认值保留在来源原文，不作为登记值。"
            )
    print(
        f"详情解析={model.get('detail_status', 'index only')}；"
        f"缺失字段={', '.join(catalog_missing_fields(model)) or 'none'}。"
    )
    _print_catalog_field_coverage(model, indent="  ")
    print(
        "该公开资料只描述官方上游型号，不验证中转渠道身份、"
        "可用性、费用或实际限制；不会修改生成能力、tokenizer 或授权。"
    )
    provider_valid = (
        model["provider"] == "google"
        if expected_kind == "decision"
        else (
            model["provider"] == "google"
            if route.get("protocol") == "google-genai"
            else route.get("protocol") == "openai-compatible"
        )
    )
    if (
        not provider_valid
        or model["model_kind"] != expected_kind
        or not model["identity_verified"]
        or model.get("detail_status") != "parsed"
    ):
        print("官方模型 ID、类型或详情页未通过精确核验；本次不会登记。")
        return
    if (
        expected_kind == "embedding"
        and model.get("output_dimension_max") is None
    ):
        print("Embedding 输出维度最大值未知；本次不会登记。")
        return
    if _ask("导入以上已核验公开字段并绑定当前 route？输入 yes：").lower() != "yes":
        print("未更改公开模型登记、API profile 或凭据。")
        return
    try:
        record = build_public_model_binding(route, model, basis)
        updated = save_public_model_binding(records, record)
        write_public_model_bindings(registry_path, updated)
    except PublicModelBindingError as exc:
        print(f"公开模型信息未能登记（{exc}）；API profile 和凭据未修改。")
        return
    print(
        f"已登记 {route['route_id']} route -> "
        f"{record['official_provider']}/{record['official_model_id']}；"
        "公开来源和 SHA-256 已保存。"
    )


def _register_scanned_catalog_routes(
    path,
    pool,
    dedicated_routes,
    route_matches,
    *,
    confirm=True,
):
    from official_model_catalog import (
        OfficialModelCatalogError,
        apply_catalog_entry,
    )
    from public_model_binding_store import (
        PublicModelBindingError,
        build_public_model_binding,
        find_public_model_binding,
        load_public_model_bindings,
        public_model_bindings_path,
        save_public_model_binding,
        write_public_model_bindings,
    )

    eligible_route_ids = {
        result["route_id"]
        for result in route_matches
        if _scanned_catalog_route_status(
            result,
            pool,
            dedicated_routes,
        )
        == "eligible"
    }

    register_all = not confirm and bool(eligible_route_ids)
    if eligible_route_ids:
        print(
            "以下 route 将使用唯一匹配且已解析的官方公开资料："
            if confirm
            else "自动登记以下唯一匹配且已解析的官方公开资料："
        )
        for result in route_matches:
            if result["route_id"] not in eligible_route_ids:
                continue
            model = result["model"]
            print(
                f"  {result['route_id']} | {result['request_model_id']} -> "
                f"{model['provider']}/{model['model_id']} ({model['model_kind']})"
            )
            coverage = _catalog_field_coverage_groups(model)
            print(
                "    字段覆盖："
                + ", ".join(
                    f"{status}={len(coverage.get(status, []))}"
                    for status in (
                        "parsed",
                        "source-only",
                        "not-published",
                        "unknown",
                    )
                )
            )
            pricing_sources = [
                source
                for source in model.get("source_documents", [])
                if source["kind"] == "pricing"
            ]
            for source in pricing_sources:
                print(
                    f"    定价来源={source['url']}；抓取时间={source['fetched_at']}；"
                    f"SHA-256={source['sha256']}"
                )
            if pricing_sources:
                _print_catalog_pricing(model, indent="    ", max_rows=6)
        if confirm:
            register_all = (
                _ask(
                    "自动登记以上全部 route 的公开资料？输入 yes 确认："
                ).lower()
                == "yes"
            )

    registered = 0
    declined = 0 if register_all else len(eligible_route_ids)
    skipped = 0
    failed = 0
    for result in route_matches:
        route_id = result["route_id"]
        model = result["model"]
        if route_id in eligible_route_ids and not register_all:
            print(f"未更改 {route_id} 的公开模型登记。")
            continue
        if result["status"] != "matched" or model is None:
            print(
                f"跳过 {route_id} | {result['request_model_id']} | "
                f"{result['status']}。"
            )
            skipped += 1
            continue
        if (
            not model.get("identity_verified")
            or model.get("detail_status") != "parsed"
        ):
            print(
                f"跳过 {route_id} | {result['request_model_id']}："
                "官方身份或详情解析未核验。"
            )
            skipped += 1
            continue

        if (
            route_id == "embedding"
            and route_id in dedicated_routes
            and model.get("output_dimension_max") is None
        ):
            print(
                f"跳过 {route_id} | {result['request_model_id']}："
                "Embedding 输出维度最大值未知，不能建立 route 绑定。"
            )
            skipped += 1
            continue

        route_label = "待审阅 route" if confirm else "route"
        print(
            f"\n{route_label}：{route_id} | {result['request_model_id']} -> "
            f"{model['provider']}/{model['model_id']} "
            f"({model['model_kind']})"
        )
        print(
            f"匹配依据={result['basis']}；"
            f"来源={model.get('source_document_url') or model['source_url']}；"
            f"目录时间={model.get('source_document_fetched_at', 'unknown')}。"
        )
        for source_document in model.get("source_documents", []):
            kind = {
                "index": "模型目录",
                "detail": "模型详情",
                "pricing": "官方定价",
                "capability": "官方能力说明",
            }.get(source_document["kind"], source_document["kind"])
            print(
                f"  来源快照({kind})={source_document['url']}；"
                f"SHA-256={source_document['sha256']}"
            )
        _print_catalog_field_coverage(model, indent="  ")
        if any(
            source_document["kind"] == "pricing"
            for source_document in model.get("source_documents", [])
        ):
            _print_catalog_pricing(model, indent="  ")
        print(
            f"context={model.get('context_window_tokens') or 'unknown'}；"
            f"max_input={model.get('max_input_tokens') or 'unknown'}；"
            f"max_output={model.get('max_output_tokens') if model.get('max_output_tokens') is not None else 'unknown'}；"
            f"输入={', '.join(model.get('input_modalities', [])) or 'unknown'}；"
            f"输出={', '.join(model.get('output_modalities', [])) or 'unknown'}。"
        )
        if route_id in dedicated_routes:
            route = dedicated_routes[route_id]
            if model["model_kind"] != route["route_id"]:
                print("专用路由与公开模型类型不匹配；不会写入登记。")
                skipped += 1
                continue
            registry_path = public_model_bindings_path(path)
            try:
                records = load_public_model_bindings(registry_path)
                existing = find_public_model_binding(records, route)
                if existing is not None:
                    print(
                        "此 route 已有公开资料登记；本次会以当前已解析的"
                        "官方快照更新该 route 记录。"
                    )
                record = build_public_model_binding(
                    route,
                    model,
                    result["basis"],
                )
                updated = save_public_model_binding(records, record)
                write_public_model_bindings(registry_path, updated)
            except (OSError, ValueError, PublicModelBindingError) as exc:
                print(f"{route_id} 的公开模型资料登记失败（{exc}）。")
                failed += 1
                continue
        elif route_id in pool:
            if model["model_kind"] != "generation":
                print("通用 API route 只登记 generation 能力；类型不匹配。")
                skipped += 1
                continue
            entry = pool[route_id]
            provider_id = f"pool-{route_id}"
            registry_path = capability_registry_path(path)
            binding_path = public_model_bindings_path(path)
            try:
                records = load_registry(registry_path)
                public_records = load_public_model_bindings(binding_path)
                endpoint_sha256 = endpoint_fingerprint(entry["base_url"])
                existing = find_capability(
                    records,
                    provider_id,
                    entry["model"],
                    endpoint_sha256,
                    entry.get("protocol", DEFAULT_GENERATION_PROTOCOL),
                )
                base_record = existing or {
                    "provider_id": provider_id,
                    "request_model_id": entry["model"],
                    "endpoint_sha256": endpoint_sha256,
                    "protocol": entry.get(
                        "protocol",
                        DEFAULT_GENERATION_PROTOCOL,
                    ),
                    "tokenizer_path": "",
                    "tokenizer_sha256": "",
                    "tokenizer_source_model_id": "",
                    "tokenizer_compatibility": "unknown",
                    "tokenizer_artifact_id": "",
                    "context_window_tokens": None,
                    "max_output_tokens": None,
                    "source_kind": "unknown",
                    "source_reference": "",
                    "source_checked_at": "",
                    "reasoning": unknown_reasoning_capability(),
                }
                record = _capability_record_v5(
                    apply_catalog_entry(base_record, model)
                )
                context_limit = (
                    base_record.get("context_window_tokens")
                    or model.get("context_window_tokens")
                )
                incompatible_limits = [
                    field
                    for field in ("max_output_tokens",)
                    if base_record.get(field) is None
                    and isinstance(model.get(field), int)
                    and context_limit is not None
                    and model[field] > context_limit
                ]
                if existing is not None:
                    print(
                        "已有非空能力值和 tokenizer 会保留；"
                        "仅补充尚未登记的公开字段。"
                    )
                if incompatible_limits:
                    print(
                        "公开限制 "
                        f"{', '.join(incompatible_limits)} 超出现有 context "
                        f"{context_limit}；为保持 registry 数据约束，本次跳过这些字段。"
                    )
                binding_route = {
                    "route_id": route_id,
                    "provider_id": provider_id,
                    "base_url": entry["base_url"],
                    "model": entry["model"],
                    "protocol": entry.get(
                        "protocol",
                        DEFAULT_GENERATION_PROTOCOL,
                    ),
                }
                binding = build_public_model_binding(
                    binding_route,
                    model,
                    result["basis"],
                )
                updated_public_records = save_public_model_binding(
                    public_records,
                    binding,
                )
                write_public_model_bindings(
                    binding_path,
                    updated_public_records,
                )
                updated = [saved for saved in records if saved is not existing]
                updated.append(record)
                save_registry(updated, registry_path)
            except (OSError, ValueError, ModelCapabilityError, OfficialModelCatalogError) as exc:
                print(f"{route_id} 的模型能力登记失败（{exc}）。")
                failed += 1
                continue
        else:
            print(f"无法安全解析 route 配置 {route_id}；未写入登记。")
            skipped += 1
            continue

        print(
            f"已登记 {route_id} -> {model['provider']}/{model['model_id']}；"
            "官方来源和内容哈希已保存。"
        )
        registered += 1

    print(
        "全池登记结果："
        f"已登记 {registered}，拒绝 {declined}，跳过 {skipped}，失败 {failed}。"
    )
    if skipped:
        print(
            "跳过项不会被猜测或强行导入；详情未解析的匹配 route "
            "可返回单路由菜单单独刷新。"
        )
    return {
        "registered": registered,
        "declined": declined,
        "skipped": skipped,
        "failed": failed,
    }


def _scanned_catalog_route_status(result, pool, dedicated_routes):
    if not isinstance(result, dict):
        return "invalid_result"
    if result.get("status") != "matched":
        return result.get("status") or "unmatched"
    model = result.get("model")
    if not isinstance(model, dict) or not model.get("identity_verified"):
        return "identity_unverified"
    if model.get("detail_status") != "parsed":
        return "detail_unparsed"

    route_id = result.get("route_id")
    if route_id in dedicated_routes:
        route = dedicated_routes[route_id]
        if model.get("model_kind") != route.get("route_id"):
            return "kind_mismatch"
        if (
            route.get("route_id") == "embedding"
            and model.get("output_dimension_max") is None
        ):
            return "embedding_dimension_unknown"
        return "eligible"
    if route_id not in pool or model.get("model_kind") != "generation":
        return "kind_mismatch"
    return "eligible"


def _sync_public_model_catalog(
    *,
    dry_run=False,
    include_all_model_details=False,
):
    from official_model_catalog import (
        OfficialModelCatalogError,
        refresh_catalog_routes,
    )

    try:
        profile_path = default_profile_path()
        pool = load_api_profile_routes(profile_path)
        dedicated_routes = load_api_profile_dedicated_model_routes(
            profile_path
        )
        selectable_routes = dict(pool)
        selectable_routes.update(dedicated_routes)
        route_descriptors = {
            route_id: {
                "request_model_id": route["model"],
                "expected_kind": (
                    dedicated_routes[route_id]["route_id"]
                    if route_id in dedicated_routes
                    else "generation"
                ),
            }
            for route_id, route in selectable_routes.items()
        }
        if not route_descriptors:
            print("API 池没有可扫描的 generation、Decision 或 Embedding route。")
            return 1

        refresh_path = profile_path
        temporary_directory = None
        if dry_run:
            temporary_directory = tempfile.TemporaryDirectory(
                prefix="translatorai-model-catalog-dry-run-"
            )
            refresh_path = Path(temporary_directory.name) / "api-pool.json"

        try:
            print(
                "正在刷新固定第一方官方模型目录和"
                + (
                    "索引列出的全部模型详情；"
                    if include_all_model_details
                    else "已配置 route 的公开详情；"
                )
                + "请求不携带 API Key。"
            )
            refresh_options = {}
            if include_all_model_details:
                refresh_options["include_all_model_details"] = True
            catalog = refresh_catalog_routes(
                refresh_path,
                route_descriptors,
                **refresh_options,
            )
        finally:
            if temporary_directory is not None:
                temporary_directory.cleanup()
    except KeyboardInterrupt:
        print("官方公开目录同步已取消；未开始登记。")
        return 130
    except (OfficialModelCatalogError, OSError, ValueError) as exc:
        print(
            "官方公开目录同步失败；未登记模型资料，"
            f"API profile 和凭据未修改（{type(exc).__name__}: {exc}）。"
        )
        return 1

    route_matches = catalog.get("route_matches", [])
    if include_all_model_details:
        detail_status_counts = {}
        for model in catalog.get("models", []):
            status = model.get("detail_status", "unknown")
            detail_status_counts[status] = detail_status_counts.get(status, 0) + 1
        document_counts = {}
        for document in catalog.get("documents", []):
            kind = document.get("kind", "unknown")
            document_counts[kind] = document_counts.get(kind, 0) + 1
        status_summary = ", ".join(
            f"{status} {count}"
            for status, count in sorted(detail_status_counts.items())
        ) or "无模型条目"
        document_summary = ", ".join(
            f"{kind} {count}"
            for kind, count in sorted(document_counts.items())
        )
        print(
            f"完整目录：{len(catalog.get('models', []))} 个模型，"
            f"详情状态 {status_summary}；文档 {document_summary}。"
        )
    if dry_run:
        eligible = 0
        skipped = 0
        print("公开目录匹配预览（未写入目录缓存或登记库）：")
        for result in route_matches:
            route_id = result.get("route_id", "unknown")
            status = _scanned_catalog_route_status(
                result,
                pool,
                dedicated_routes,
            )
            if status == "eligible":
                model = result["model"]
                print(
                    f"  可登记 {route_id} | {result['request_model_id']} -> "
                    f"{model['provider']}/{model['model_id']} "
                    f"({model['model_kind']})"
                )
                eligible += 1
            else:
                print(
                    f"  跳过 {route_id} | "
                    f"{result.get('request_model_id', 'unknown')} | {status}"
                )
                skipped += 1
        print(
            f"预览结果：可登记 {eligible}，跳过 {skipped}；"
            "临时目录已清理，API profile 和持久登记库未修改。"
        )
        return 0

    result = _register_scanned_catalog_routes(
        profile_path,
        pool,
        dedicated_routes,
        route_matches,
        confirm=False,
    )
    return 1 if result["failed"] else 0


def _manage_model_capabilities(path, settings):
    from official_model_catalog import (
        OfficialModelCatalogError,
        apply_catalog_entry,
        catalog_missing_fields,
        describe_match,
        load_catalog_cache,
        match_catalog_routes,
        match_catalog_model,
        refresh_catalog,
        refresh_catalog_routes,
    )
    from public_model_binding_store import (
        PublicModelBindingError,
        load_public_model_bindings,
        public_model_bindings_path,
        remove_public_model_binding,
        write_public_model_bindings,
    )

    pool = settings[0]
    dedicated_routes = settings[6] if len(settings) > 6 else {}
    selectable_routes = dict(pool)
    for route_key, route in dedicated_routes.items():
        selectable_routes[route_key] = {
            "base_url": route["base_url"],
            "model": route["model"],
            "protocol": route["protocol"],
            "model_origin_class": route.get("model_origin_class", "unknown"),
        }
    route_options = _api_choice_options(selectable_routes)
    route_options.append(
        (
            "__scan_public_model_catalog__",
            "刷新并匹配全部已配置 route 的模型 ID",
        )
    )
    slot = select_option(
        "选择 route 登记模型资料，或先扫描整个 API 池：",
        tuple(route_options),
    )
    if slot == "__scan_public_model_catalog__":
        scan_action = select_option(
            "全池扫描只访问固定厂商的官方公开 Markdown，不携带 API Key：",
            (
                ("refresh", "刷新官方索引和匹配模型详情"),
                ("cache", "使用本机公开目录缓存"),
                ("back", "返回"),
            ),
            default="refresh",
        )
        if scan_action == "back" or scan_action is None:
            return
        route_descriptors = {
            route_id: {
                "request_model_id": route["model"],
                "expected_kind": (
                    dedicated_routes[route_id]["route_id"]
                    if route_id in dedicated_routes
                    else "generation"
                ),
            }
            for route_id, route in selectable_routes.items()
        }
        try:
            if scan_action == "refresh":
                catalog = refresh_catalog_routes(path, route_descriptors)
            else:
                catalog = load_catalog_cache(path)
                if catalog is not None:
                    catalog["route_matches"] = match_catalog_routes(
                        route_descriptors, catalog["models"]
                    )
        except OfficialModelCatalogError as exc:
            print(f"全池官方公开目录不可用（{exc}）。")
            catalog = None
            if scan_action == "refresh" and _ask(
                "是否改用上次成功抓取的公开目录缓存？输入 yes："
            ).lower() == "yes":
                try:
                    catalog = load_catalog_cache(path)
                    if catalog is not None:
                        catalog["route_matches"] = match_catalog_routes(
                            route_descriptors, catalog["models"]
                        )
                except OfficialModelCatalogError as cache_error:
                    print(f"本机公开目录缓存不可用（{cache_error}）。")
        if catalog is None:
            print("没有可用目录缓存；API profile 和登记文件未修改。")
            return
        print("API 池模型 ID 匹配结果（未验证第三方渠道的实际转发身份）：")
        for result in catalog["route_matches"]:
            model = result["model"]
            if model is None:
                print(
                    f"  {result['route_id']} | {result['request_model_id']} | "
                    f"{result['status']}"
                )
                continue
            print(
                f"  {result['route_id']} | {result['request_model_id']} | "
                f"{result['status']} | "
                f"{model['provider']}/{model['model_id']} | "
                f"kind={model['model_kind']} | "
                f"detail={model.get('detail_status', 'index only')}"
            )
        if any(
            result["status"] == "matched"
            and result["model"].get("detail_status") != "parsed"
            for result in catalog["route_matches"]
        ):
            print(
                "部分 route 尚无已解析详情页；可选中该 route 单独刷新，"
                "详情未解析时不会导入。"
            )
        next_action = select_option(
            "全池扫描已完成：",
            (
                ("all", "预览后一次确认，批量登记所有可核验匹配"),
                ("one", "只选择一条 route 继续"),
                ("back", "返回"),
            ),
            default="all",
        )
        if next_action == "all":
            _register_scanned_catalog_routes(
                path,
                pool,
                dedicated_routes,
                catalog["route_matches"],
            )
            return
        if next_action in (None, "back"):
            return
        slot = _select_api(
            "选择一个 route 继续登记（每条 route 仍需单独确认）：",
            selectable_routes,
        )
    if slot in dedicated_routes:
        _manage_dedicated_public_model_binding(path, dedicated_routes[slot])
        return
    if slot not in pool:
        return
    entry = pool[slot]
    provider_id = f"pool-{slot}"
    endpoint_sha256 = endpoint_fingerprint(entry["base_url"])
    registry_path = capability_registry_path(path)
    records = load_registry(registry_path)
    existing = find_capability(
        records,
        provider_id,
        entry["model"],
        endpoint_sha256,
        entry.get("protocol", DEFAULT_GENERATION_PROTOCOL),
    )
    if existing is not None:
        print(
            f"当前绑定：{provider_id}/{entry['model']} "
            f"({entry.get('protocol', DEFAULT_GENERATION_PROTOCOL)})"
        )
        print(
            f"Tokenizer 状态：{tokenizer_match_status(existing)}；"
            f"context={existing['context_window_tokens'] or 'unknown'}；"
            f"max_input={existing.get('max_input_tokens') or 'unknown'}；"
            f"output={existing['max_output_tokens'] or 'unknown'}；"
            f"来源类型={existing['source_kind']}；"
            f"reasoning={existing.get('reasoning', unknown_reasoning_capability())['status']}。"
        )
        if "field_sources" in existing:
            print(f"官方模型映射：{existing['official_model_id'] or 'unknown'}。")
            for field, source in existing["field_sources"].items():
                if source:
                    print(f"{field} 来源：{source['reference']}（{source['checked_at']}）。")
        if "field_coverage" in existing:
            _print_catalog_field_coverage(
                {"field_coverage": existing["field_coverage"]},
                indent="  ",
            )
    options = [
        ("refresh", "刷新官方公开资料并自动匹配"),
        ("cache", "使用本机公开资料缓存"),
        ("manual", "手动登记或更新能力"),
    ]
    if existing is not None:
        options.extend(
            (
                ("remove", "移除当前模型能力登记"),
                ("back", "返回上级菜单"),
            )
        )
    else:
        options.append(("back", "返回上级菜单"))
    action = select_option(
        "模型能力登记（公开文档请求不携带 API Key）：",
        tuple(options),
        default="refresh",
    )
    if action in {"refresh", "cache"}:
        try:
            catalog = (
                refresh_catalog(path, entry["model"])
                if action == "refresh"
                else load_catalog_cache(path)
            )
        except OfficialModelCatalogError as exc:
            print(f"官方公开目录不可用（{exc}）。")
            catalog = None
            if action == "refresh" and _ask(
                "是否改用上次成功抓取的公开目录缓存？输入 yes："
            ).lower() == "yes":
                try:
                    catalog = load_catalog_cache(path)
                except OfficialModelCatalogError as cache_error:
                    print(f"本机公开目录缓存不可用（{cache_error}）。")
        if catalog is None:
            print("没有可用的本机公开目录缓存；未更改模型能力登记。")
            return
        match_result = match_catalog_model(entry["model"], catalog["models"])
        basis, match = describe_match(match_result, entry["model"])
        if match is None:
            print(
                f"官方目录未找到与请求 ID {entry['model']} 精确对应的模型；"
                "不会按名称或近似拼写猜测。"
            )
            print("可重新进入此菜单选择手动登记；当前 registry 未修改。")
            return
        model = match["model"]
        print(
            f"公开模型：{model['display_name']} ({model['provider']}/{model['model_id']})"
        )
        if model["description"]:
            print(f"公开简介：{model['description']}")
        print(f"匹配依据：{match['basis']}；请求 ID：{entry['model']}。")
        print(f"官方来源：{model.get('source_document_url') or model['source_url']}")
        print(f"目录缓存时间：{catalog['refreshed_at']}。")
        print(
            f"公开字段：context={model['context_window_tokens'] or 'unknown'}；"
            f"max_input={model['max_input_tokens'] or 'unknown'}；"
            f"max_output={model['max_output_tokens'] if model['max_output_tokens'] is not None else 'unknown'}；"
            f"input={', '.join(model['input_modalities']) or 'unknown'}；"
            f"output={', '.join(model['output_modalities']) or 'unknown'}；"
            f"endpoints={', '.join(model['supported_endpoints']) or 'unknown'}；"
            f"features={', '.join(model['supported_features']) or 'unknown'}。"
        )
        print(f"模型详情解析：{model.get('detail_status', 'index only')}。")
        if model["model_kind"] == "embedding":
            dimension = (
                f"{model['output_dimension_min'] or 'unknown'}-"
                f"{model['output_dimension_max'] or 'unknown'}"
            )
            print(f"模型类型：embedding；公开输出维度范围={dimension}。")
        elif model["model_kind"] == "decision":
            print("模型类型：decision；按专用 Decision API 使用。")
        if model["max_output_tokens"] == 0:
            print("该模型声明零输出 tokens；能力登记中的输出上限将保持 unknown。")
        print(f"生命周期：{model['lifecycle']}；Tokenizer：unknown。")
        missing = catalog_missing_fields(model)
        print(f"缺失字段：{', '.join(missing) if missing else 'none'}。")
        _print_catalog_field_coverage(model, indent="  ")
        print(
            "审查状态：等待本次操作确认。官方资料描述上游型号，"
            "不证明渠道实际映射、可用性或费用。"
        )
        if not model["identity_verified"]:
            print("官方页面尚未核实规范 API ID；本次不会登记。")
            return
        if model["model_kind"] != "generation":
            print(
                f"模型类型 {model['model_kind']} 与通用 generation route 不匹配；"
                "不会写入 generation capability registry。"
            )
            return
        if model.get("detail_status") != "parsed":
            print("官方详情页未成功解析；本次不会登记。")
            return
        if _ask("导入以上已核验公开字段？输入 yes：").lower() != "yes":
            print("未更改模型能力登记、API profile 或凭据。")
            return
        base_record = existing or {
            "provider_id": provider_id,
            "request_model_id": entry["model"],
            "endpoint_sha256": endpoint_sha256,
            "protocol": entry.get("protocol", DEFAULT_GENERATION_PROTOCOL),
            "tokenizer_path": "",
            "tokenizer_sha256": "",
            "tokenizer_source_model_id": "",
            "tokenizer_compatibility": "unknown",
            "tokenizer_artifact_id": "",
            "context_window_tokens": None,
            "max_output_tokens": None,
            "source_kind": "unknown",
            "source_reference": "",
            "source_checked_at": "",
            "reasoning": unknown_reasoning_capability(),
        }
        record = _capability_record_v5(
            apply_catalog_entry(base_record, model)
        )
        updated = [
            saved
            for saved in records
            if saved is not existing
        ]
        updated.append(record)
        save_registry(updated, registry_path)
        print(
            "已登记官方模型映射和逐字段来源；已存在的能力值未覆盖，"
            "Tokenizer 保持 unknown。"
        )
        return
    if action == "remove" and existing is not None:
        if _ask(
            "移除该模型的能力登记及对应公开资料，不改 API profile 或凭据。"
            "确认？输入 yes："
        ).lower() == "yes":
            try:
                binding_path = public_model_bindings_path(path)
                public_records = load_public_model_bindings(binding_path)
                binding_route = {
                    "route_id": slot,
                    "provider_id": provider_id,
                    "base_url": entry["base_url"],
                    "model": entry["model"],
                    "protocol": entry.get(
                        "protocol",
                        DEFAULT_GENERATION_PROTOCOL,
                    ),
                }
                updated_public, removed_public = remove_public_model_binding(
                    public_records,
                    binding_route,
                )
                if removed_public:
                    write_public_model_bindings(binding_path, updated_public)
                save_registry(
                    [record for record in records if record is not existing],
                    registry_path,
                )
                detail = (
                    "及对应公开资料"
                    if removed_public
                    else ""
                )
                print(
                    f"模型能力登记{detail}已移除；"
                    "API profile 和凭据未更改。"
                )
            except (OSError, ValueError, PublicModelBindingError) as exc:
                print(
                    f"模型登记未能完整移除（{exc}）；"
                    "请重新检查当前 route 的两份登记文件。"
                )
        return
    if action != "manual":
        return

    print(
        "能力项来自配置者引用的资料，不由系统认证，也不会改变数据授权或请求路由。"
    )
    print(
        "登记按当前 API、协议、模型和 endpoint 精确绑定；API 池已配置不代表 "
        "tokenizer 或上下文限制已知。"
    )
    print(
        "若要运行 /knowledge-plan，需填写与该请求模型匹配的 tokenizer.json、"
        "context window、最大输出和资料来源；无法核实时请保留未知，不要按模型名猜测。"
    )
    print(
        "手动登记只保存非秘密能力声明，不读取 Key、不请求配置的 API endpoint，"
        "也不修改 API profile。"
    )
    if existing is None:
        existing = {
            "tokenizer_path": "",
            "tokenizer_sha256": "",
            "context_window_tokens": None,
            "max_input_tokens": None,
            "max_output_tokens": None,
            "source_kind": "unknown",
            "source_reference": "",
            "source_checked_at": "",
            "reasoning": unknown_reasoning_capability(),
        }
    tokenizer_label = (
        Path(existing["tokenizer_path"]).name
        if existing["tokenizer_path"]
        else "unknown"
    )
    tokenizer_input = input(
        "本机 tokenizer.json 路径（留空保留，输入 - 清除）"
        f" [{tokenizer_label}] > "
    ).strip()
    if tokenizer_input == "-":
        tokenizer_path = ""
        tokenizer_sha256 = ""
    elif tokenizer_input:
        tokenizer_path, tokenizer_sha256 = tokenizer_metadata(tokenizer_input)
    else:
        tokenizer_path = existing["tokenizer_path"]
        tokenizer_sha256 = existing["tokenizer_sha256"]

    tokenizer_source_model_id = existing.get("tokenizer_source_model_id", "")
    tokenizer_compatibility = existing.get(
        "tokenizer_compatibility",
        "legacy_unverified" if existing["tokenizer_path"] else "unknown",
    )
    tokenizer_artifact_id = existing.get("tokenizer_artifact_id", "")
    if not tokenizer_path:
        tokenizer_source_model_id = ""
        tokenizer_compatibility = "unknown"
        tokenizer_artifact_id = ""
    else:
        displayed_compatibility = (
            tokenizer_compatibility
            if tokenizer_compatibility in {"exact", "approximate", "unknown"}
            else "unknown"
        )
        compatibility_input = input(
            "Tokenizer 关系（exact/approximate/unknown；近似必须显式 opt-in）"
            f" [{displayed_compatibility}] > "
        ).strip()
        if compatibility_input:
            if compatibility_input not in {"exact", "approximate", "unknown"}:
                raise ValueError(
                    "Tokenizer 关系必须是 exact、approximate 或 unknown。"
                )
            tokenizer_compatibility = compatibility_input
        elif tokenizer_compatibility == "legacy_unverified":
            tokenizer_compatibility = "unknown"
        if tokenizer_compatibility in {"exact", "approximate"}:
            tokenizer_source_input = input(
                "Tokenizer 来源模型 ID"
                f" [{tokenizer_source_model_id or entry['model']}] > "
            ).strip()
            tokenizer_source_model_id = (
                tokenizer_source_input or tokenizer_source_model_id or entry["model"]
            )
            artifact_input = input(
                "Tokenizer artifact ID/不可变 revision"
                f" [{tokenizer_artifact_id}] > "
            ).strip()
            tokenizer_artifact_id = artifact_input or tokenizer_artifact_id
        else:
            tokenizer_source_model_id = ""
            tokenizer_artifact_id = ""

    context_window_tokens = _optional_capability_limit(
        input,
        "Context window tokens",
        existing["context_window_tokens"],
    )
    max_input_tokens = _optional_capability_limit(
        input,
        "最大输入 tokens（不同于 context window）",
        existing.get("max_input_tokens"),
    )
    max_output_tokens = _optional_capability_limit(
        input,
        "最大输出 tokens",
        existing["max_output_tokens"],
    )
    source_kind = select_option(
        "能力声明的资料类型",
        (
            ("unknown", "未知"),
            ("official_docs", "上游官方文档（未认证）"),
            ("provider_docs", "Provider 文档（未认证）"),
            ("channel_docs", "渠道文档（未认证）"),
            ("user_supplied", "用户提供资料（未认证）"),
        ),
        default=existing["source_kind"],
    )
    if source_kind is None:
        return
    if source_kind == "unknown":
        source_reference = ""
        source_checked_at = ""
    else:
        source_reference = input(
            "资料标题或公开引用（不含密钥、私有参数）"
            f" [{existing['source_reference']}] > "
        ).strip() or existing["source_reference"]
        source_checked_at = input(
            "资料核对日期（YYYY-MM-DD）"
            f" [{existing['source_checked_at']}] > "
        ).strip() or existing["source_checked_at"]

    reasoning = _collect_reasoning_capability(
        entry.get("protocol", DEFAULT_GENERATION_PROTOCOL),
        existing.get("reasoning"),
        source_kind,
    )
    if reasoning is None:
        print("未更改模型能力登记、API profile 或凭据。")
        return

    record = {
        "provider_id": provider_id,
        "request_model_id": entry["model"],
        "endpoint_sha256": endpoint_sha256,
        "protocol": entry.get("protocol", DEFAULT_GENERATION_PROTOCOL),
        "tokenizer_path": tokenizer_path,
        "tokenizer_sha256": tokenizer_sha256,
        "tokenizer_source_model_id": tokenizer_source_model_id,
        "tokenizer_compatibility": tokenizer_compatibility,
        "tokenizer_artifact_id": tokenizer_artifact_id,
        "context_window_tokens": context_window_tokens,
        "max_input_tokens": max_input_tokens,
        "max_output_tokens": max_output_tokens,
        "source_kind": source_kind,
        "source_reference": source_reference,
        "source_checked_at": source_checked_at,
        "reasoning": reasoning,
    }
    record["official_model_id"] = existing.get("official_model_id", "")
    record["field_sources"] = dict(existing.get("field_sources", {}))
    for field, changed in (
        (
            "tokenizer",
            tokenizer_path != existing["tokenizer_path"]
            or tokenizer_sha256 != existing["tokenizer_sha256"]
            or tokenizer_source_model_id
            != existing.get("tokenizer_source_model_id", "")
            or tokenizer_compatibility
            != existing.get("tokenizer_compatibility", "legacy_unverified")
            or tokenizer_artifact_id
            != existing.get("tokenizer_artifact_id", ""),
        ),
        ("context_window_tokens", context_window_tokens != existing["context_window_tokens"]),
        ("max_input_tokens", max_input_tokens != existing.get("max_input_tokens")),
        ("max_output_tokens", max_output_tokens != existing["max_output_tokens"]),
    ):
        if changed:
            record["field_sources"][field] = (
                {"kind": source_kind, "reference": source_reference, "checked_at": source_checked_at}
                if source_kind != "unknown" else None
            )
    record = _capability_record_v5(record)
    updated_records = [
        saved
        for saved in records
        if not (
            saved["provider_id"] == provider_id
            and saved["request_model_id"] == entry["model"]
            and saved["endpoint_sha256"] == endpoint_sha256
            and saved["protocol"]
            == entry.get("protocol", DEFAULT_GENERATION_PROTOCOL)
        )
    ]
    updated_records.append(record)
    if _ask(
        "确认仅保存此非秘密模型能力声明？输入 yes："
    ).lower() != "yes":
        print("未更改模型能力登记、API profile 或凭据。")
        return
    save_registry(updated_records, registry_path)
    tokenizer_label = (
        Path(tokenizer_path).name
        if tokenizer_path
        else "unknown"
    )
    print(
        f"已保存 {provider_id}/{entry['model']} 的能力声明；"
        f"tokenizer={tokenizer_label}，"
        f"tokenizer_relation={tokenizer_compatibility}，"
        f"tokenizer_source_model={tokenizer_source_model_id or 'unknown'}，"
        f"source={source_kind}。"
    )
    if tokenizer_compatibility == "approximate":
        print(
            "Tokenizer 是跨型号近似映射；预算计划和抽取必须显式传入 "
            "--allow-approximate-tokenizer。"
        )


def _manage_saved_profile(path, settings):
    options = (
        ("use", "使用当前 API 池"),
        ("add", "新增 API 并分配职责"),
        ("assignments", "重新分配职责与回退"),
        ("edit", "编辑 API endpoint、协议或模型 ID"),
        ("models", "刷新模型目录并选择请求模型"),
        ("test", "发送一次合成协议请求测试"),
        ("origin", "登记或清除模型来源证据"),
        ("decision", "配置或停用 Gemini Decision 1"),
        ("embedding", "配置或停用文本嵌入 Provider"),
        ("rotate", "轮换 API Key"),
        ("remove", "移除 API 并重绑职责"),
        ("clear", "清除整个 API 池及其引用凭据"),
        ("reasoning", "配置职责推理意图"),
        ("cancel", "取消本次运行"),
    )
    actions = {
        "add": _add_saved_api,
        "assignments": _reassign_saved_api_roles,
        "edit": _edit_saved_api,
        "models": _refresh_api_models,
        "test": _test_api_connection,
        "origin": _edit_saved_api_origin,
        "reasoning": _manage_saved_reasoning_intents,
        "decision": _manage_saved_decision,
        "embedding": _manage_saved_embedding,
        "rotate": _rotate_saved_api_key,
        "remove": _remove_saved_api,
        "clear": _clear_saved_api_pool,
    }
    while True:
        action = select_option(
            "API 池管理：",
            options,
            default="use",
        )
        if action == "use":
            return settings
        if action is None or action == "cancel":
            return None
        updated = actions[action](path, settings)
        if updated is _PROFILE_CLEARED:
            return _PROFILE_CLEARED
        settings = updated


def _new_api_probe_menu(settings):
    options = (
        ("models", "查询模型目录并选择请求模型"),
        ("test", "发送一次合成协议请求测试"),
        ("continue", "继续保存或使用配置"),
    )
    while True:
        action = select_option(
            "API endpoint 检查（默认不联网）：",
            options,
            default="continue",
        )
        if action in (None, "continue"):
            return settings
        if action == "models":
            settings = _refresh_api_models(None, settings)
        elif action == "test":
            settings = _test_api_connection(None, settings)


def _main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    interactive_session = False
    line_mode = False
    manage_capabilities = False
    sync_public_model_catalog = False
    dry_run = False
    include_all_model_details = False
    if args[:1] == ["--interactive"]:
        interactive_session = True
        args.pop(0)
        if args[:1] == ["--line-mode"]:
            line_mode = True
            args.pop(0)
        if args:
            print("交互配置模式不接受工作流参数。")
            return 2
    elif args[:1] == ["--manage-capabilities"]:
        manage_capabilities = True
        args.pop(0)
        if args[:1] == ["--line-mode"]:
            line_mode = True
            args.pop(0)
        if args:
            print("模型能力管理模式不接受其他参数。")
            return 2
    elif args[:1] == ["--sync-public-model-catalog"]:
        sync_public_model_catalog = True
        args.pop(0)
        accepted_flags = {"--dry-run", "--all-model-details"}
        if any(argument not in accepted_flags for argument in args) or any(
            args.count(argument) > 1 for argument in accepted_flags
        ):
            print(
                "--sync-public-model-catalog 只接受 --dry-run 和 "
                "--all-model-details，且每个参数最多一次。"
            )
            return 2
        dry_run = "--dry-run" in args
        include_all_model_details = "--all-model-details" in args
    elif "--dry-run" in args:
        print("--dry-run 只能与 --sync-public-model-catalog 一起使用。")
        return 2
    elif "--all-model-details" in args:
        print("--all-model-details 只能与 --sync-public-model-catalog 一起使用。")
        return 2
    elif "--line-mode" in args:
        print("--line-mode 只能与 --interactive 或 --manage-capabilities 一起使用。")
        return 2
    os.environ.pop(_TEMP_API_SESSION_ENV, None)
    if sync_public_model_catalog:
        return _sync_public_model_catalog(
            dry_run=dry_run,
            include_all_model_details=include_all_model_details,
        )
    if manage_capabilities:
        try:
            profile_path = default_profile_path()
            pool = load_api_profile_routes(profile_path)
            dedicated_routes = load_api_profile_dedicated_model_routes(
                profile_path
            )
            safe_settings = (pool, {}, "", {}, {}, None, dedicated_routes)
            print(
                "模型资料登记只读取已校验的非秘密路由字段；"
                "按需读取官方公开文档时不携带 API Key；"
                "不读取系统凭据，也不修改 API profile。"
            )
            _manage_model_capabilities(profile_path, safe_settings)
            return 0
        except KeyboardInterrupt:
            print("已取消模型能力登记；API profile 和凭据未修改。")
            return 130
        except EOFError:
            print("输入已结束，模型能力登记未完成；API profile 和凭据未修改。")
            return 1
        except (ValueError, OSError, ModelCapabilityError) as exc:
            print(
                f"模型能力登记失败（{type(exc).__name__}）；"
                "未修改 API profile 或凭据。"
            )
            return 1
    if args == ["--clear-all"]:
        try:
            removed = clear_profile()
            print("已清除向导保存的 API 池及其引用凭据。" if removed else "没有已保存的 API 池。")
            return 0
        except (ValueError, CredentialStoreError, OSError, json.JSONDecodeError) as exc:
            print(f"清除失败：{exc}")
            return 1
    if len(args) == 2 and args[0] == "--clear-api":
        slot = args[1]
        try:
            path = default_profile_path()
            with path.open(encoding="utf-8") as stream:
                profile = json.load(stream)
            if slot not in profile.get("pool", {}):
                raise ValueError(f"API 标识不存在：{slot}")
            remaining = [name for name in profile["pool"] if name != slot]
            if not remaining:
                raise ValueError("这是最后一个 API；请使用 --clear-all。")
            assignments = profile["assignments"]
            http_slots, http_embedding = get_profile_http_consent_targets(
                path=path
            )
            allowed_http_slots, allowed_http_embedding = _confirm_http_targets(
                http_slots,
                embedding=http_embedding,
            )
            affected = [role for role, assigned in assignments.items() if assigned == slot]
            replacement = ""
            if affected:
                print(f"移除 {slot} 后需为以下职责选择替代 API：{', '.join(affected)}")
                replacement = _select_api(
                    "替代 API：",
                    {
                        name: profile["pool"][name]
                        for name in remaining
                    },
                )
                if replacement not in remaining:
                    raise ValueError("替代 API 不存在，未更改配置。")
            if profile.get("fallback") == slot:
                print("该 API 同时是备用 API；移除后将停用备用回退。")

            def authorize(provider, categories):
                print(f"API {provider} 需要新增授权：{', '.join(categories)}。")
                return _ask("确认这些数据类别可交由该 API 处理？输入 yes：").lower() == "yes"

            clear_profile_api(
                slot,
                replacement,
                authorize,
                validate_url=validate_provider_base_url,
                path=path,
                allow_insecure_http_slots=allowed_http_slots,
                allow_insecure_http_embedding=allowed_http_embedding,
            )
            print(f"已清除 API {slot}；剩余配置已保存。")
            return 0
        except (ValueError, PermissionError, CredentialStoreError, OSError, json.JSONDecodeError) as exc:
            print(f"清除失败：{exc}")
            return 1
    if args == ["--help"] or args == ["-h"]:
        print(
            "用法：configure_api_pool.py "
            "[--interactive [--line-mode] | --clear-all | --clear-api <标识> | "
            "--manage-capabilities [--line-mode] | "
            "--sync-public-model-catalog [--all-model-details] [--dry-run] | "
            "--knowledge | --rebuild-tm-embeddings] -- <入口参数>"
        )
        print("--clear-all 清除向导保存的 API 池及其引用凭据。")
        print("--clear-api <标识> 清除单个 API，并按需改派其职责。")
        print(
            "--manage-capabilities 管理非秘密模型能力声明，不读取 API 凭据；"
            "可追加 --line-mode 强制编号交互。"
        )
        print(
            "--sync-public-model-catalog 刷新固定官方来源，并自动登记精确匹配的模型；"
            "追加 --all-model-details 抓取索引列出的全部模型详情；"
            "追加 --dry-run 仅联网预览，不写入持久目录或登记库。"
        )
        print("默认启动 Kakuyomu 翻译编排；--knowledge 启动知识候选抽取。")
        print("--rebuild-tm-embeddings 创建经来源核验的 TM 候选，不改写现有 TM。")
        print("可将配置保存到当前用户系统密钥库；不提供参数时仅配置。")
        return 0
    mode = args.pop(0) if args and args[0] in {
        "--knowledge",
        "--rebuild-tm-embeddings",
    } else None
    if args and args[0] == "--":
        args.pop(0)
    try:
        profile_path = _persistent_profile_path()
        if profile_path is None and not args:
            print(
                "此平台无法持久化 API 凭据；统一入口配置需要 Windows 或 Linux 系统密钥库。"
            )
            return 1
        if profile_path is not None:
            try:
                recovered_cleanup = retry_pending_credential_cleanup(
                    path=profile_path
                )
            except CredentialStoreError as exc:
                print(f"警告：旧 API 凭据清理仍未完成；当前配置可继续使用。{exc}")
            else:
                if recovered_cleanup:
                    print("已核对并完成此前未清理的 API 凭据记录。")
        using_saved_profile = False
        manage_saved_profile = False
        allowed_http_slots = set()
        allowed_http_embedding = False
        if profile_path and profile_path.is_file() and _ask("发现已保存的 API 池，使用它？[Y/n]：", "yes").lower() in {"y", "yes"}:
            using_saved_profile = True
            if interactive_session:
                manage_saved_profile = _ask(
                    "是否管理已保存的 API 池？[y/N]："
                ).lower() in {"y", "yes"}
                if not manage_saved_profile:
                    print(
                        "已选择保存的 API 池；进入工作流菜单前不会读取其凭据。"
                    )
                    if _ask(
                        "是否在当前隔离会话继续到工作流菜单？[Y/n]：",
                        "yes",
                    ).lower() not in {"y", "yes"}:
                        print("配置已完成，已返回统一入口。")
                        return 0
                    print(
                        "Provider 操作会在预检和明确确认后加载保存的凭据。"
                    )
                    from translator_cli import run_session

                    return run_session(line_mode=line_mode)
            version = get_profile_version(path=profile_path)
            http_slots, http_embedding = get_profile_http_consent_targets(
                path=profile_path
            )
            allowed_http_slots, allowed_http_embedding = _confirm_http_targets(
                http_slots,
                embedding=http_embedding,
            )
            settings = load_profile(
                validate_provider_base_url,
                path=profile_path,
                allow_insecure_http_slots=allowed_http_slots,
                allow_insecure_http_embedding=allowed_http_embedding,
            )
            if version == 1 and _ask(
                "将 v1 配置迁移到 v2？迁移会保留旧凭据引用并创建不含 Key 的备份。输入 yes 迁移："
            ).lower() == "yes":
                settings, backup_path = migrate_v1_profile(
                    validate_provider_base_url,
                    path=profile_path,
                    allow_insecure_http_slots=allowed_http_slots,
                    allow_insecure_http_embedding=allowed_http_embedding,
                )
                print(f"已升级配置；旧配置备份为 {backup_path.name}。")
            if version < 4 and _ask(
                "是否将旧配置的职责拆分为 v4 独立角色？旧路由会作为默认值，并保留不含 Key 的旧 profile 备份。[y/N]："
            ).lower() in {"y", "yes"}:
                settings, _ = _upgrade_saved_profile_roles(
                    profile_path,
                    settings,
                )
            elif version == 4 and _ask(
                "是否将 v4 profile 升级为 v5 模型来源分类？未知来源会保留为 unknown，高暴露请求将被拒绝。[y/N]："
            ).lower() in {"y", "yes"}:
                settings, _ = _upgrade_saved_profile_origins(
                    profile_path,
                    settings,
                )
            if get_profile_version(path=profile_path) < 6 and _ask(
                "是否将 API 池升级到 v6 并显式绑定当前支持的 Chat 协议？"
                "原有 endpoint、model ID、职责、授权、回退和凭据引用将保留；"
                "未声明的模型来源保持 unknown。[y/N]："
            ).lower() in {"y", "yes"}:
                settings, backup_path = upgrade_profile_protocol(
                    validate_url=validate_provider_base_url,
                    path=profile_path,
                    allow_insecure_http_slots=allowed_http_slots,
                    allow_insecure_http_embedding=allowed_http_embedding,
                )
                print(f"已升级到 API 池 v6；旧 profile 备份为 {backup_path.name}。")
            if manage_saved_profile or (
                not interactive_session
                and _ask("是否管理已保存的 API 池？[y/N]：").lower()
                in {"y", "yes"}
            ):
                settings = _manage_saved_profile(profile_path, settings)
                if settings is _PROFILE_CLEARED:
                    return 0
                if settings is None:
                    print("已取消本次运行。")
                    return 0
            print("已加载保存的 API 池；未连接服务。")
        else:
            settings = configure()
            if len(settings) >= 6:
                allowed_http_slots = {
                    slot
                    for slot, entry in settings[0].items()
                    if entry.get("allow_insecure_http") is True
                }
                allowed_http_embedding = (
                    settings[5] is not None
                    and settings[5].get("allow_insecure_http") is True
                )
            if interactive_session:
                settings = _new_api_probe_menu(settings)
            if profile_path and _ask(
                "保存 API 池和 Key 供下次使用？输入 yes 保存："
            ).lower() == "yes":
                save_profile(
                    *settings[:5],
                    validate_provider_base_url,
                    embedding=settings[5],
                    reasoning_intents={},
                    path=profile_path,
                    profile_version=CURRENT_PROFILE_VERSION,
                )
                using_saved_profile = True
                print("已保存配置和系统凭据；服务可用性尚未验证。")
            elif profile_path is None:
                print("当前平台不支持持久化 API 凭据；配置仅在本次进程中使用。")
            else:
                print("本次配置未保存；只在当前隔离工作流会话中有效。")
        if interactive_session:
            continue_session = _ask(
                "是否在当前隔离会话继续到工作流菜单？[Y/n]：",
                "yes",
            ).lower() in {"y", "yes"}
            if not continue_session:
                print("配置已完成，已返回统一入口。")
                return 0
            if not using_saved_profile:
                activate(*settings)
                os.environ[_TEMP_API_SESSION_ENV] = "1"
                print(
                    "临时配置已在当前隔离会话激活；"
                    "选择工作流后仍会显示操作摘要并逐项确认。"
                )
            else:
                print(
                    "已选择保存的 API 池；工作流 Provider 操作会在预检和"
                    "明确确认后加载凭据。"
                )
                settings = None
            from translator_cli import run_session

            return run_session(line_mode=line_mode)
        decision = None
        if (
            profile_path
            and profile_path.is_file()
            and get_profile_version(path=profile_path) >= 7
        ):
            decision = load_decision_binding(
                validate_provider_base_url,
                path=profile_path,
                allow_insecure_http_slots=allowed_http_slots,
                allow_insecure_http_embedding=allowed_http_embedding,
            )
        activation_options = {}
        if using_saved_profile and profile_path:
            activation_options["reasoning_intents"] = (
                get_profile_reasoning_intents(path=profile_path)
            )
            activation_options["credential_profile_path"] = profile_path
            activation_options["credential_profile_sha256"] = (
                get_profile_digest(path=profile_path)
            )
        if decision is None:
            activate(
                *settings,
                **activation_options,
            )
        else:
            activate(
                *settings,
                decision=decision,
                **activation_options,
            )
        if not args:
            print("未提供工作流参数；本次运行未调用 Provider。")
            print("请使用 python scripts/configure_api_pool.py -- <工作流参数> 启动。")
            return 0
        if mode == "--knowledge":
            from scripts.auto_extract_knowledge import main as extract_knowledge
            old_argv = sys.argv
            try:
                sys.argv = ["auto_extract_knowledge.py", *args]
                return extract_knowledge() or 0
            finally:
                sys.argv = old_argv
        if mode == "--rebuild-tm-embeddings":
            from scripts.rebuild_tm_embeddings import main as rebuild_embeddings
            return rebuild_embeddings(args) or 0
        from scripts.run_kakuyomu_workflow import main as run_workflow
        return run_workflow(args)
    except KeyboardInterrupt:
        print("\n已取消。")
        return 130
    except EOFError:
        print("\n输入结束，API 配置未完成。")
        return 1
    except (ValueError, PermissionError, CredentialStoreError, OSError) as exc:
        print(f"配置失败：{exc}")
        return 1


def _probe_saved_slot(slot):
    try:
        path = default_profile_path()
        route = load_api_profile_routes(path, include_profile_digest=True).get(slot)
        if route is None or urlsplit(route["base_url"]).scheme != "https":
            print("请选择已保存的 HTTPS API 标识。")
            return 2
        print(
            f"API {slot}，目标 {_api_endpoint_label(route)}，"
            f"模型 {route['model']}，协议 {route['protocol']}。"
        )
        print("发送一次程序内固定合成文本，可能产生用量。")
        if _ask("确认探测，请输入 yes：").lower() != "yes":
            print("探测已取消。")
            return 0
        key = load_profile_credential(
            "pool", path=path, expected_profile_sha256=route["profile_sha256"], slot=slot
        )
        result = probe_generation(
            route["base_url"],
            key,
            route["model"],
            protocol=route["protocol"],
            confirmed_fixed_probe=True,
        )
    except ApiProbeError as exc:
        details = [exc.category]
        if exc.status_code is not None:
            details.append(f"HTTP={exc.status_code}")
        if exc.response_stage is not None:
            details.append(f"阶段={exc.response_stage}")
        print(f"API 探测失败（{'，'.join(details)}）。")
        return 1
    except ContentSafetyReviewRequired:
        print("安全门禁要求审核，未发送合成请求。")
        return 1
    except (ValueError, CredentialStoreError, OSError):
        print("API 配置或凭据无法读取，未发送合成请求。")
        return 1
    except (EOFError, KeyboardInterrupt):
        print("探测已中断。")
        return 130

    print(
        "响应通过协议解析。"
        f" 输入 token={result.prompt_tokens}，输出 token={result.completion_tokens}，"
        f"耗时={result.latency_ms} ms，"
        f"固定应答={'匹配' if result.synthetic_marker_matched else '不匹配'}。"
    )
    return 0 if result.synthetic_marker_matched else 1


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["--probe-saved"]:
        if len(args) != 2:
            print("用法：python scripts/configure_api_pool.py --probe-saved <API 标识>")
            return 2
        return _probe_saved_slot(args[1])
    force_lines = args[:2] in (
        ["--interactive", "--line-mode"],
        ["--manage-capabilities", "--line-mode"],
    )
    with force_line_mode(force_lines):
        return _main(args)


if __name__ == "__main__":
    raise SystemExit(main())
