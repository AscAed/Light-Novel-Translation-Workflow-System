"""Interactive API pool setup for the existing workflow."""

import getpass
import json
import os
import re
import sys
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
from api_pool_diagnostics import load_api_profile_routes
from api_pool_store import (
    clear_profile,
    clear_profile_api,
    default_profile_path,
    get_profile_http_consent_targets,
    get_profile_version,
    load_decision_binding,
    load_embedding_binding,
    load_profile,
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
    save_registry,
    tokenizer_match_status,
    tokenizer_metadata,
)
from pipeline import (
    provider_url_requires_http_consent,
    validate_provider_base_url,
)
from credential_store import CredentialStoreError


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
                "0) API 默认 1) 3072 2) 1536 3) 768 [0]：",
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
):
    activate_provider_environment(
        pool,
        assignments,
        fallback,
        grants,
        keys,
        embedding,
        decision,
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
    print(
        f"将向 Gemini {service} endpoint 发送一条固定 synthetic probe；"
        "不包含小说原文、译文、知识或 TM。"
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


def _manage_model_capabilities(path, settings):
    pool = settings[0]
    slot = _select_api("为哪个已配置 API 登记模型能力？", pool)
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
    )
    if existing is not None:
        print(
            f"当前绑定：{provider_id}/{entry['model']} "
            f"({entry.get('protocol', DEFAULT_GENERATION_PROTOCOL)})"
        )
        print(
            f"Tokenizer 状态：{tokenizer_match_status(existing)}；"
            f"context={existing['context_window_tokens'] or 'unknown'}；"
            f"output={existing['max_output_tokens'] or 'unknown'}；"
            f"来源类型={existing['source_kind']}。"
        )
        action = select_option(
            "模型能力登记",
            (
                ("update", "登记或更新当前模型能力"),
                ("remove", "移除当前模型能力登记"),
                ("back", "返回上级菜单"),
            ),
            default="update",
        )
        if action != "update":
            if action == "remove" and _ask(
                "仅移除该模型的非秘密能力登记，不改 API profile 或凭据。确认？输入 yes："
            ).lower() == "yes":
                save_registry(
                    [
                        record
                        for record in records
                        if record is not existing
                    ],
                    registry_path,
                )
                print("模型能力登记已移除；API profile 和凭据未更改。")
            return

    print(
        "能力项来自配置者引用的资料，不由系统认证，也不会改变数据授权或请求路由。"
    )
    if existing is None:
        existing = {
            "tokenizer_path": "",
            "tokenizer_sha256": "",
            "context_window_tokens": None,
            "max_output_tokens": None,
            "source_kind": "unknown",
            "source_reference": "",
            "source_checked_at": "",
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

    context_window_tokens = _optional_capability_limit(
        input,
        "Context window tokens",
        existing["context_window_tokens"],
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

    record = {
        "provider_id": provider_id,
        "request_model_id": entry["model"],
        "endpoint_sha256": endpoint_sha256,
        "protocol": entry.get("protocol", DEFAULT_GENERATION_PROTOCOL),
        "tokenizer_path": tokenizer_path,
        "tokenizer_sha256": tokenizer_sha256,
        "context_window_tokens": context_window_tokens,
        "max_output_tokens": max_output_tokens,
        "source_kind": source_kind,
        "source_reference": source_reference,
        "source_checked_at": source_checked_at,
    }
    updated_records = [
        saved
        for saved in records
        if not (
            saved["provider_id"] == provider_id
            and saved["request_model_id"] == entry["model"]
            and saved["endpoint_sha256"] == endpoint_sha256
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
        f"tokenizer={tokenizer_label}，source={source_kind}。"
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
        ("cancel", "取消本次运行"),
    )
    actions = {
        "add": _add_saved_api,
        "assignments": _reassign_saved_api_roles,
        "edit": _edit_saved_api,
        "models": _refresh_api_models,
        "test": _test_api_connection,
        "origin": _edit_saved_api_origin,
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
    elif "--line-mode" in args:
        print("--line-mode 只能与 --interactive 或 --manage-capabilities 一起使用。")
        return 2
    os.environ.pop(_TEMP_API_SESSION_ENV, None)
    if manage_capabilities:
        try:
            profile_path = default_profile_path()
            pool = load_api_profile_routes(profile_path)
            safe_settings = (pool, {}, "", {}, {}, None)
            print(
                "模型能力登记只读取已校验的非秘密路由字段；"
                "不读取系统凭据、不联网，也不修改 API profile。"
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
            "--knowledge | --rebuild-tm-embeddings] -- <入口参数>"
        )
        print("--clear-all 清除向导保存的 API 池及其引用凭据。")
        print("--clear-api <标识> 清除单个 API，并按需改派其职责。")
        print(
            "--manage-capabilities 管理非秘密模型能力声明，不读取 API 凭据；"
            "可追加 --line-mode 强制编号交互。"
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
                    path=profile_path,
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
        if decision is None:
            activate(*settings)
        else:
            activate(*settings, decision=decision)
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


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    force_lines = args[:2] in (
        ["--interactive", "--line-mode"],
        ["--manage-capabilities", "--line-mode"],
    )
    with force_line_mode(force_lines):
        return _main(args)


if __name__ == "__main__":
    raise SystemExit(main())
