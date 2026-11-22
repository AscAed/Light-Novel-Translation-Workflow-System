"""Interactive API pool setup for the existing workflow."""

import getpass
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api_pool import FALLBACK_ENV, POOL_ENV
from api_pool_store import (
    clear_profile,
    clear_profile_api,
    default_profile_path,
    get_profile_http_consent_targets,
    get_profile_version,
    load_profile,
    migrate_v1_profile,
    provider_model_identity,
    required_categories_for_role,
    save_profile,
    upgrade_profile_model_origins,
    upgrade_profile_roles,
)
from pipeline import (
    provider_url_requires_http_consent,
    validate_provider_base_url,
)
from windows_credentials import CredentialStoreError


ROLES = (
    ("ANNOTATION_MODEL", "上下文标注", "识别说话人、指代和上下文线索；需要日语理解与结构化 JSON"),
    ("KNOWLEDGE_MODEL", "知识抽取", "从单话或全书提取术语、人物与剧情知识；需要证据定位和结构化输出"),
    ("INITIAL_MODEL", "初译", "日中理解和忠实翻译，能够遵循指令；需要足够上下文及稳定响应"),
    ("PROOFREAD_MODEL", "校对与定向返工", "对照原文和译文发现并修订问题；需要较强推理和稳定结构"),
    ("REFLECTION_MODEL", "反思重译", "结合校对意见重新翻译；需要理解原文、现有译文和问题反馈"),
    ("STYLE_MODEL", "润色", "中文表达、人物语气和原意保持；需要稳定的长文本生成能力"),
)
ALL_CATEGORIES = ("source_text", "translation_text", "book_knowledge")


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
    if not producer or not evidence or not verified_at:
        raise ValueError("模型来源分类必须填写生产方、依据和核验日期。")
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


def _persistent_profile_path():
    return default_profile_path() if os.name == "nt" else None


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
    print("API 池配置（支持 OpenAI 兼容的文本生成接口）")
    print("最低要求：至少一个端点 URL、模型 ID、可用 Key，以及对应数据类别授权。")
    print("缺少配置时无法调用知识抽取或翻译；连接与模型质量需要另行验证。")
    print("每个已接入职责：")
    for _, title, description in ROLES:
        print(f"  {title}：{description}")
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
        model = _ask("渠道模型 ID：")
        if not model:
            print("模型 ID 不能为空。")
            continue
        pool[slot] = {"base_url": url, "model": model}
        if allow_insecure_http:
            pool[slot]["allow_insecure_http"] = True
    if not pool:
        raise ValueError("至少需要一个 API。")
    names = ", ".join(pool)
    assignments = {}
    for env_name, title, _ in ROLES:
        slot = _ask(f"{title}使用哪个 API（{names}）：")
        if slot not in pool:
            raise ValueError(f"{title}所选 API 不存在。")
        assignments[env_name] = slot
    reviewer_slot = _ask(
        f"可选终审使用哪个独立 API（{names}；留空表示暂不配置）："
    )
    if reviewer_slot:
        if reviewer_slot not in pool:
            raise ValueError("终审所选 API 不存在。")
        reviewer_identity = provider_model_identity(pool[reviewer_slot])
        if reviewer_identity in {
            provider_model_identity(pool[assignments["INITIAL_MODEL"]]),
            provider_model_identity(pool[assignments["PROOFREAD_MODEL"]]),
        }:
            raise ValueError(
                "终审模型必须与初译及校对/返工模型使用不同的端点和模型。"
            )
        assignments["FINAL_REVIEW_MODEL"] = reviewer_slot
    fallback = _ask(f"临时错误时的备用 API（{names}；留空表示不回退）：")
    if fallback and (fallback not in pool or fallback in assignments.values()):
        raise ValueError("备用 API 必须存在且不同于所有已选择的主 API。")
    grants = {}
    used = set(assignments.values()) | ({fallback} if fallback else set())
    active_pool = {slot: pool[slot] for slot in sorted(used)}
    origins = _collect_model_origins(active_pool)
    for slot, origin in origins.items():
        active_pool[slot].update(origin)
    for slot in sorted(used):
        key = getpass.getpass(f"API {slot} 的 Key（不显示）：")
        if not key:
            raise ValueError(f"API {slot} 的 Key 不能为空。")
        keys[slot] = key
        categories = set()
        for role, assigned in assignments.items():
            if assigned == slot:
                categories.update(required_categories_for_role(role))
        if slot == fallback:
            categories.update(ALL_CATEGORIES)
        print(f"API {slot} 可能接收：{', '.join(sorted(categories))}。")
        if _ask("确认授权这些类别用于相应职责？输入 yes 确认：").lower() != "yes":
            raise PermissionError("未获明确授权，未启用 API 池。")
        grants[f"pool-{slot}"] = sorted(categories)
    embedding = _configure_embedding()
    return active_pool, assignments, fallback, grants, keys, embedding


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
        embedding = {"provider": provider, "protocol": protocol, "model": model}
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
    if not model or model != model.strip():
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


def activate(pool, assignments, fallback, grants, keys, embedding=None):
    for role, _, _ in ROLES:
        os.environ.pop(role, None)
    os.environ.pop("FINAL_REVIEW_MODEL", None)
    for name in tuple(os.environ):
        if name.startswith("TRANSLATORAI_POOL_KEY_"):
            os.environ.pop(name, None)
    os.environ.pop("TRANSLATORAI_EMBEDDING_CONFIG", None)
    os.environ.pop("TRANSLATORAI_EMBEDDING_KEY", None)
    os.environ[POOL_ENV] = json.dumps(pool)
    active_grants = {
        provider: set(categories) for provider, categories in grants.items()
    }
    if embedding is not None:
        provider = embedding["provider"].lower()
        active_grants.setdefault(provider, set()).add("source_text")
        runtime_embedding = {
            key: value
            for key, value in embedding.items()
            if key not in {"api_key", "credential_ref", "grants"}
        }
        os.environ["TRANSLATORAI_EMBEDDING_CONFIG"] = json.dumps(
            runtime_embedding,
            ensure_ascii=False,
        )
        os.environ["TRANSLATORAI_EMBEDDING_KEY"] = embedding["api_key"]
    os.environ["PROVIDER_DATA_POLICY"] = json.dumps(
        {provider: sorted(categories) for provider, categories in active_grants.items()},
        ensure_ascii=False,
    )
    os.environ["ENABLE_JYQF_FALLBACK"] = "false"
    os.environ["ENABLE_GEMINI_FALLBACK"] = "false"
    os.environ[FALLBACK_ENV] = f"pool:{fallback}" if fallback else ""
    for slot, key in keys.items():
        os.environ[f"TRANSLATORAI_POOL_KEY_{slot.upper()}"] = key
    for env_name, slot in assignments.items():
        os.environ[env_name] = f"pool:{slot}"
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
    names = ", ".join(pool)
    print("按旧配置的实际路由预填职责；直接回车保留默认 API。")
    for env_name, title, _ in ROLES:
        default = defaults[env_name]
        slot = _ask(
            f"{title}使用哪个 API（{names}）[{default}]：",
            default,
        )
        if slot not in pool:
            raise ValueError(f"{title}所选 API 不存在。")
        assignments[env_name] = slot

    if "FINAL_REVIEW_MODEL" in old_assignments:
        default = old_assignments["FINAL_REVIEW_MODEL"]
        reviewer = _ask(
            f"可选终审使用哪个独立 API（{names}；留空表示不配置）[{default}]：",
            default,
        )
        if reviewer:
            if reviewer not in pool:
                raise ValueError("终审所选 API 不存在。")
            assignments["FINAL_REVIEW_MODEL"] = reviewer

    print("新职责映射：")
    for env_name, title, _ in ROLES:
        print(f"  {title}：{assignments[env_name]}")
    if "FINAL_REVIEW_MODEL" in assignments:
        print(f"  终审：{assignments['FINAL_REVIEW_MODEL']}")
    if fallback:
        print(f"  临时错误备用：{fallback}")
    if _ask("确认保存职责拆分？输入 yes：").lower() != "yes":
        print("未更改已保存配置。")
        return settings, None
    model_origins = _collect_model_origins(pool, embedding)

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


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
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
                replacement = _ask(f"替代 API（{', '.join(remaining)}）：")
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
            "[--clear-all | --clear-api <标识> | --knowledge | --rebuild-tm-embeddings] -- <入口参数>"
        )
        print("--clear-all 清除向导保存的 API 池及其引用凭据。")
        print("--clear-api <标识> 清除单个 API，并按需改派其职责。")
        print("默认启动 Kakuyomu 翻译编排；--knowledge 启动知识候选抽取。")
        print("--rebuild-tm-embeddings 创建经来源核验的 TM 候选，不改写现有 TM。")
        print("可将配置保存到当前 Windows 用户账户；不提供参数时仅配置。")
        return 0
    mode = args.pop(0) if args and args[0] in {
        "--knowledge",
        "--rebuild-tm-embeddings",
    } else None
    if args and args[0] == "--":
        args.pop(0)
    try:
        profile_path = _persistent_profile_path()
        if profile_path and profile_path.is_file() and _ask("发现已保存的 API 池，使用它？[Y/n]：", "yes").lower() in {"y", "yes"}:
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
            elif version == 1 and _ask(
                "将 v1 配置迁移到 v2？迁移会保留旧凭据引用并创建不含 Key 的备份。输入 yes 迁移："
            ).lower() == "yes":
                settings, backup_path = migrate_v1_profile(
                    validate_provider_base_url,
                    path=profile_path,
                    allow_insecure_http_slots=allowed_http_slots,
                    allow_insecure_http_embedding=allowed_http_embedding,
                )
                print(f"已升级配置；旧配置备份为 {backup_path.name}。")
            print("已加载保存的 API 池；未连接服务。")
        else:
            settings = configure()
            if _ask("保存 API 池和 Key 供下次使用？输入 yes 保存：").lower() == "yes":
                save_profile(
                    *settings[:5],
                    validate_provider_base_url,
                    embedding=settings[5],
                    path=profile_path,
                )
                print("已保存配置和 Windows 凭据；服务可用性尚未验证。")
        activate(*settings)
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
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。")
        return 1
    except (ValueError, PermissionError, CredentialStoreError, OSError) as exc:
        print(f"配置失败：{exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
