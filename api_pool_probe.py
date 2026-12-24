"""Explicit, synthetic-only checks for configured generation API endpoints."""

from dataclasses import dataclass
from datetime import datetime, timezone
import http.client
import json
import math
import re
import socket
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from api_protocols import (
    DEFAULT_GENERATION_PROTOCOL,
    SUPPORTED_GENERATION_PROTOCOLS,
    build_generation_request,
    extract_model_ids,
    generation_endpoint,
    models_endpoint,
    parse_generation_response,
    protocol_headers,
)
from embedding_provider import is_valid_gemini_embedding_dimensionality
from pipeline import validate_provider_base_url


_TIMEOUT_SECONDS = 10
_MAX_RESPONSE_BYTES = 1_048_576
_MAX_MODEL_IDS = 200
_REQUEST_ID = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
_SYNTHETIC_MARKER = "TRANSLATORAI_API_TEST_OK"
_SYNTHETIC_PROMPT = f"Reply with exactly: {_SYNTHETIC_MARKER}"
_CONFIRMED_PROBE_MAX_TOKENS = 512
_PROBE_MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}\Z")


class ApiProbeError(RuntimeError):
    def __init__(self, category, message, *, status_code=None, response_stage=None):
        self.category = category
        self.status_code = status_code
        self.response_stage = response_stage
        super().__init__(message)


@dataclass(frozen=True)
class ModelCatalogMetadata:
    model_id: str
    context_window_tokens: int | None
    max_input_tokens: int | None
    max_output_tokens: int | None


@dataclass(frozen=True)
class ModelCatalog:
    model_ids: tuple[str, ...]
    truncated: bool
    fetched_at_utc: str
    metadata: tuple[ModelCatalogMetadata, ...] = ()

    def metadata_for(self, model_id):
        return next(
            (item for item in self.metadata if item.model_id == model_id),
            None,
        )


@dataclass(frozen=True)
class ApiProbeResult:
    request_id: str | None
    response_model: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    latency_ms: int
    vector_dimensions: int | None = None
    capabilities: tuple[str, ...] = ()
    cached_input_tokens: int | None = None
    synthetic_marker_matched: bool | None = None


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


def _fixed_generation_payload(protocol, model, *, max_tokens):
    return build_generation_request(
        protocol,
        model=model,
        messages=[{"role": "user", "content": _SYNTHETIC_PROMPT}],
        temperature=0,
        max_tokens=max_tokens,
    )


def _encode_request_payload(payload):
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _generation_failure_stage(protocol, decoded):
    stage = "generation_protocol"
    if isinstance(decoded.get("error"), dict):
        return f"{stage}.provider_error"
    if protocol != "openai-compatible-chat":
        return stage
    choices = decoded.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        return f"{stage}.missing_choice"
    choice = choices[0]
    if choice.get("finish_reason") == "length":
        return f"{stage}.output_limit"
    if choice.get("finish_reason") != "stop":
        return f"{stage}.unsupported_finish"
    return f"{stage}.invalid_message"


def _request_json(
    base_url,
    api_key,
    *,
    protocol,
    operation,
    payload=None,
    allow_insecure_http=False,
    synthetic_model=None,
):
    if not isinstance(api_key, str) or not api_key or any(
        ord(character) < 0x20 or ord(character) == 0x7F
        for character in api_key
    ):
        raise ApiProbeError("invalid_key", "API Key 格式无效。")
    try:
        endpoint = validate_provider_base_url(
            base_url,
            allow_insecure_http=allow_insecure_http,
        )
    except (TypeError, ValueError) as exc:
        raise ApiProbeError("invalid_endpoint", "API endpoint 格式无效或未授权。") from exc

    try:
        endpoint = (
            models_endpoint(endpoint, protocol)
            if operation == "models"
            else generation_endpoint(endpoint, protocol)
        )
        headers = protocol_headers(protocol, api_key)
    except ValueError as exc:
        raise ApiProbeError(
            "unsupported_protocol",
            "所选 API 协议不受支持。",
        ) from exc

    body = None
    if payload is not None:
        body = _encode_request_payload(payload)
        from outbound_content_safety import require_outbound_network_safety

        fixed_synthetic_request = (
            operation == "generate"
            and isinstance(synthetic_model, str)
            and _PROBE_MODEL_ID.fullmatch(synthetic_model)
            and urlsplit(endpoint).scheme == "https"
            and body == _encode_request_payload(
                _fixed_generation_payload(
                    protocol, synthetic_model, max_tokens=_CONFIRMED_PROBE_MAX_TOKENS
                )
            )
        )
        if not fixed_synthetic_request:
            require_outbound_network_safety(
                body,
                endpoint=endpoint,
                operation="api_pool_probe_request",
            )
        headers["Content-Type"] = "application/json"
    request = Request(
        endpoint,
        data=body,
        headers=headers,
        method="POST" if body is not None else "GET",
    )
    opener = build_opener(_NoRedirectHandler())
    try:
        with opener.open(request, timeout=_TIMEOUT_SECONDS) as response:
            response_body = response.read(_MAX_RESPONSE_BYTES + 1)
            response_headers = response.headers
    except HTTPError as exc:
        status = exc.code
        exc.close()
        if 300 <= status < 400:
            raise ApiProbeError(
                "redirect_blocked",
                "endpoint 返回重定向；为避免转发 API Key，已拒绝跟随。",
                status_code=status,
            ) from None
        if status == 401:
            category, message = "unauthorized", "认证失败（HTTP 401）。"
        elif status == 403:
            category, message = "forbidden", "权限不足（HTTP 403）。"
        elif status == 404:
            category, message = "not_found", "endpoint 不支持此 API 路径（HTTP 404）。"
        elif status == 429:
            category, message = "rate_limited", "请求被限流（HTTP 429）。"
        elif status >= 500:
            category, message = "server_error", f"服务端错误（HTTP {status}）。"
        else:
            category, message = "http_error", f"endpoint 拒绝请求（HTTP {status}）。"
        raise ApiProbeError(category, message, status_code=status) from None
    except (TimeoutError, socket.timeout) as exc:
        raise ApiProbeError("timeout", "endpoint 请求超时。") from exc
    except URLError as exc:
        if isinstance(exc.reason, (TimeoutError, socket.timeout)):
            raise ApiProbeError("timeout", "endpoint 请求超时。") from exc
        raise ApiProbeError("network_error", "无法连接到 API endpoint。") from exc
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise ApiProbeError("network_error", "API endpoint 请求失败。") from exc

    if len(response_body) > _MAX_RESPONSE_BYTES:
        raise ApiProbeError("response_too_large", "endpoint 响应超过 1 MiB 限制。")
    try:
        decoded = json.loads(response_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiProbeError(
            "invalid_response",
            "endpoint 未返回有效 UTF-8 JSON。",
            response_stage="json_decode",
        ) from exc
    if not isinstance(decoded, dict):
        raise ApiProbeError(
            "invalid_response", "endpoint 返回的数据结构无效。", response_stage="json_object"
        )
    return decoded, response_headers


def list_models(
    base_url,
    api_key,
    *,
    protocol=DEFAULT_GENERATION_PROTOCOL,
    allow_insecure_http=False,
):
    """Read the model identifiers exposed by the selected protocol endpoint."""
    decoded, _ = _request_json(
        base_url,
        api_key,
        protocol=protocol,
        operation="models",
        allow_insecure_http=allow_insecure_http,
    )
    parsed_model_ids, has_more = extract_model_ids(protocol, decoded)
    if parsed_model_ids is None:
        raise ApiProbeError(
            "invalid_catalog",
            "模型目录不包含所选协议对应的模型列表。",
        )
    model_ids = parsed_model_ids[:_MAX_MODEL_IDS]
    metadata = tuple(
        ModelCatalogMetadata(
            model_id=model_id,
            context_window_tokens=_catalog_limit(
                protocol,
                decoded,
                model_id,
                "context_window",
            ),
            max_input_tokens=_catalog_limit(
                protocol,
                decoded,
                model_id,
                "input",
            ),
            max_output_tokens=_catalog_limit(
                protocol,
                decoded,
                model_id,
                "output",
            ),
        )
        for model_id in model_ids
    )
    return ModelCatalog(
        tuple(model_ids),
        truncated=len(parsed_model_ids) > _MAX_MODEL_IDS or has_more,
        fetched_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        metadata=metadata,
    )


def _catalog_limit(protocol, decoded, model_id, kind):
    """Return an explicitly reported limit for one exact catalog model ID."""
    if protocol == "google-interactions":
        data = decoded.get("models")
        id_field = "name"
        prefix = "models/"
        fields = {
            "context_window": ("contextWindowTokens", "context_window_tokens"),
            "input": ("inputTokenLimit", "input_token_limit"),
            "output": ("outputTokenLimit", "output_token_limit"),
        }[kind]
    elif protocol == "anthropic-messages":
        data = decoded.get("data")
        id_field = "id"
        prefix = ""
        fields = {
            "context_window": ("context_window_tokens", "context_length"),
            "input": ("max_input_tokens",),
            "output": ("max_tokens",),
        }[kind]
    else:
        data = decoded.get("data")
        id_field = "id"
        prefix = ""
        fields = {
            "context_window": ("context_window_tokens", "context_window", "context_length"),
            "input": ("max_input_tokens",),
            "output": ("max_output_tokens", "max_completion_tokens"),
        }[kind]

    if not isinstance(data, list):
        return None
    matching = []
    for item in data:
        if not isinstance(item, dict):
            continue
        candidate_id = item.get(id_field)
        if not isinstance(candidate_id, str):
            continue
        if prefix and candidate_id.startswith(prefix):
            candidate_id = candidate_id[len(prefix):]
        if candidate_id != model_id:
            continue
        reported = [item[field] for field in fields if field in item]
        if any(
            isinstance(value, bool)
            or not isinstance(value, int)
            or not 1 <= value <= 1_000_000_000
            for value in reported
        ):
            return None
        values = set(reported)
        if len(values) > 1:
            return None
        if values:
            matching.extend(values)
    unique_values = set(matching)
    return next(iter(unique_values)) if len(unique_values) == 1 else None


def test_generation(
    base_url,
    api_key,
    model_id,
    *,
    protocol=DEFAULT_GENERATION_PROTOCOL,
    allow_insecure_http=False,
    confirmed_fixed_probe=False,
):
    """Probe a single generation endpoint without returning its response text."""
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
        raise ApiProbeError("invalid_model", "API 模型 ID 无效。")

    started = time.monotonic()
    if protocol not in SUPPORTED_GENERATION_PROTOCOLS:
        raise ApiProbeError("unsupported_protocol", "所选 API 协议不受支持。")
    try:
        payload = _fixed_generation_payload(
            protocol,
            model_id,
            max_tokens=_CONFIRMED_PROBE_MAX_TOKENS if confirmed_fixed_probe is True else 4,
        )
    except ValueError as exc:
        raise ApiProbeError(
            "invalid_request",
            "无法为所选协议构造合成请求。",
        ) from exc

    decoded, response_headers = _request_json(
        base_url,
        api_key,
        protocol=protocol,
        operation="generate",
        payload=payload,
        allow_insecure_http=allow_insecure_http,
        synthetic_model=model_id if confirmed_fixed_probe is True else None,
    )
    try:
        response = parse_generation_response(protocol, decoded)
    except ValueError as exc:
        raise ApiProbeError(
            "invalid_response",
            "endpoint 未返回有效的文本生成结果。",
            response_stage=_generation_failure_stage(protocol, decoded),
        ) from exc

    request_id = response_headers.get("x-request-id") or decoded.get("id")
    if not isinstance(request_id, str) or not _REQUEST_ID.fullmatch(request_id):
        request_id = None
    response_model = decoded.get("model")
    if (
        not isinstance(response_model, str)
        or not response_model
        or response_model != response_model.strip()
        or len(response_model) > 256
    ):
        response_model = None

    return ApiProbeResult(
        request_id=request_id,
        response_model=response_model,
        prompt_tokens=response.usage.prompt_tokens,
        completion_tokens=response.usage.completion_tokens,
        latency_ms=max(0, int((time.monotonic() - started) * 1000)),
        synthetic_marker_matched=(
            response.choices[0].finish_reason == "stop"
            and response.choices[0].message.content.strip() == _SYNTHETIC_MARKER
        ) if confirmed_fixed_probe is True else None,
    )


def test_chat_completion(
    base_url,
    api_key,
    model_id,
    *,
    allow_insecure_http=False,
):
    """Backward-compatible name for the default Chat probe."""
    return test_generation(
        base_url,
        api_key,
        model_id,
        protocol=DEFAULT_GENERATION_PROTOCOL,
        allow_insecure_http=allow_insecure_http,
    )


def _google_probe_client(api_key, *, confirmed_fixed_probe=False):
    if not isinstance(api_key, str) or not api_key or any(
        ord(character) < 0x20 or ord(character) == 0x7F
        for character in api_key
    ):
        raise ApiProbeError("invalid_key", "Google API Key 格式无效。")
    try:
        from google import genai
        from google.genai import types
        from outbound_content_safety import guarded_httpx2_sync_client

        return genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                api_version="v1beta",
                timeout=_TIMEOUT_SECONDS * 1000,
                retry_options=types.HttpRetryOptions(attempts=1),
                httpx_client=guarded_httpx2_sync_client(
                    timeout=_TIMEOUT_SECONDS,
                    allow_confirmed_synthetic_probe=(
                        confirmed_fixed_probe is True
                    ),
                ),
            ),
        )
    except ApiProbeError:
        raise
    except Exception:
        raise ApiProbeError(
            "client_error",
            "无法创建 Google Gemini SDK client。",
        ) from None


def _google_probe_error(service, error):
    status = getattr(error, "status_code", None)
    if (
        isinstance(status, bool)
        or not isinstance(status, int)
        or not 100 <= status <= 599
    ):
        response = getattr(error, "response", None)
        status = getattr(response, "status_code", None)
    if (
        isinstance(status, bool)
        or not isinstance(status, int)
        or not 100 <= status <= 599
    ):
        status = getattr(error, "code", None)
    if (
        isinstance(status, bool)
        or not isinstance(status, int)
        or not 100 <= status <= 599
    ):
        status = None
    if status == 401:
        category, detail = "unauthorized", "认证失败（HTTP 401）。"
    elif status == 403:
        category, detail = "forbidden", "权限不足（HTTP 403）。"
    elif status == 404:
        category, detail = "not_found", "模型或 API 路径不存在（HTTP 404）。"
    elif status == 429:
        category, detail = "rate_limited", "请求被限流（HTTP 429）。"
    elif isinstance(status, int) and status >= 500:
        category, detail = "server_error", f"服务端错误（HTTP {status}）。"
    elif "timeout" in type(error).__name__.lower():
        category, detail = "timeout", "请求超时。"
    else:
        category, detail = "provider_error", "Google Gemini API 拒绝或未完成请求。"
    return ApiProbeError(
        category,
        f"Gemini {service} synthetic probe failed：{detail}",
        status_code=status if isinstance(status, int) else None,
    )


def _close_google_probe_client(client):
    close = getattr(client, "close", None)
    if callable(close):
        try:
            close()
        except Exception:
            pass


def _decision_answer_field(answer, name):
    if isinstance(answer, dict):
        return answer.get(name)
    return getattr(answer, name, None)


def _finite_probability(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        value = float(value)
    except (OverflowError, ValueError):
        return None
    return value if math.isfinite(value) and 0 <= value <= 1 else None


def _valid_decision_probability_distribution(probabilities, expected_labels):
    if not isinstance(probabilities, dict) or set(probabilities) != set(
        expected_labels
    ):
        return False
    values = []
    for probability in probabilities.values():
        normalized = _finite_probability(probability)
        if normalized is None:
            return False
        values.append(normalized)
    return abs(math.fsum(values) - 1.0) <= 0.01


def _validate_gemini_decision_probe_answers(answers):
    if not isinstance(answers, dict) or set(answers) != {
        "synthetic_noul",
        "synthetic_choice",
        "synthetic_score",
    }:
        return False

    noul = answers["synthetic_noul"]
    probability = _decision_answer_field(noul, "noul")
    confidence = _finite_probability(_decision_answer_field(noul, "confidence"))
    if (
        _decision_answer_field(noul, "type") != "noul"
        or _finite_probability(probability) is None
        or not 0.01 <= float(probability) <= 0.99
        or confidence is None
        or abs(confidence - max(float(probability), 1 - float(probability))) > 0.01
    ):
        return False

    choice = answers["synthetic_choice"]
    selected = _decision_answer_field(choice, "choice")
    choice_probabilities = _decision_answer_field(choice, "probabilities")
    choice_confidence = _finite_probability(
        _decision_answer_field(choice, "confidence")
    )
    choice_labels = {"correct", "incorrect"}
    if (
        _decision_answer_field(choice, "type") != "choice"
        or not isinstance(selected, str)
        or selected not in choice_labels
        or not _valid_decision_probability_distribution(
            choice_probabilities,
            choice_labels,
        )
        or choice_confidence is None
        or abs(choice_confidence - choice_probabilities[selected]) > 0.01
    ):
        return False

    score = answers["synthetic_score"]
    score_labels = {"0", "1", "2"}
    score_probabilities = _decision_answer_field(score, "probabilities")
    score_value = _decision_answer_field(score, "score")
    score_confidence = _finite_probability(
        _decision_answer_field(score, "confidence")
    )
    normalized_score = None
    if not isinstance(score_value, bool) and isinstance(score_value, (int, float)):
        try:
            normalized_score = float(score_value)
        except (OverflowError, ValueError):
            pass
    expected_legend = {
        "0": "The arithmetic statement is incorrect.",
        "1": "The arithmetic statement is uncertain.",
        "2": "The arithmetic statement is correct.",
    }
    if (
        _decision_answer_field(score, "type") != "score"
        or _decision_answer_field(score, "legend") != expected_legend
        or not _valid_decision_probability_distribution(
            score_probabilities,
            score_labels,
        )
        or normalized_score is None
        or not math.isfinite(normalized_score)
        or not 0 <= normalized_score <= 2
        or abs(
            normalized_score
            - math.fsum(
                int(label) * score_probabilities[label]
                for label in score_labels
            )
        )
        > 0.01
        or score_confidence is None
    ):
        return False

    return True


def probe_gemini_decision(
    api_key,
    *,
    model_id="gemini-decision-1",
    confirmed_fixed_probe=False,
):
    """Check Noul, Choice, and Score with fixed synthetic input."""
    if model_id != "gemini-decision-1":
        raise ApiProbeError("invalid_model", "Gemini Decision 模型 ID 无效。")

    client = _google_probe_client(
        api_key,
        confirmed_fixed_probe=confirmed_fixed_probe,
    )
    started = time.monotonic()
    try:
        try:
            response = client.decisions.create(
                model=model_id,
                input=(
                    "TranslatorAI synthetic API probe. "
                    "Statement: 2 + 2 = 4."
                ),
                questions={
                    "synthetic_noul": {
                        "type": "noul",
                        "criteria": {
                            "true_description": "The arithmetic statement is correct.",
                            "false_description": "The arithmetic statement is incorrect.",
                        },
                        "instructions": (
                            "Evaluate only whether the fixed arithmetic "
                            "statement is correct."
                        ),
                    },
                    "synthetic_choice": {
                        "type": "choice",
                        "criteria": {
                            "correct": "The arithmetic statement is correct.",
                            "incorrect": "The arithmetic statement is incorrect.",
                        },
                        "instructions": (
                            "Choose the description that best matches the fixed "
                            "arithmetic statement."
                        ),
                    },
                    "synthetic_score": {
                        "type": "score",
                        "criteria": [
                            "The arithmetic statement is incorrect.",
                            "The arithmetic statement is uncertain.",
                            "The arithmetic statement is correct.",
                        ],
                        "instructions": (
                            "Score only the correctness of the fixed arithmetic "
                            "statement using the ordered criteria."
                        ),
                    },
                },
            )
        except Exception as exc:
            raise _google_probe_error("Decision", exc) from None
    finally:
        _close_google_probe_client(client)

    answers = getattr(response, "answers", None)
    if not _validate_gemini_decision_probe_answers(answers):
        raise ApiProbeError(
            "invalid_response",
            "Gemini Decision API 未返回有效的 Noul、Choice 与 Score 结果。",
        )

    from gemini_decision import (
        _reported_cached_input_tokens,
        _reported_input_tokens,
    )

    return ApiProbeResult(
        request_id=None,
        response_model=model_id,
        prompt_tokens=_reported_input_tokens(response),
        completion_tokens=None,
        latency_ms=max(0, int((time.monotonic() - started) * 1000)),
        capabilities=("noul", "choice", "score"),
        cached_input_tokens=_reported_cached_input_tokens(response),
    )


def probe_gemini_embedding(
    api_key,
    *,
    model_id="gemini-embedding-2",
    output_dimensionality=None,
    confirmed_fixed_probe=False,
):
    """Check one Embedding 2 binding with fixed synthetic input."""
    if model_id != "gemini-embedding-2":
        raise ApiProbeError("invalid_model", "Gemini Embedding 模型 ID 无效。")
    if output_dimensionality is not None and not is_valid_gemini_embedding_dimensionality(
        output_dimensionality
    ):
        raise ApiProbeError("invalid_model", "Gemini Embedding 输出维度无效。")

    client = _google_probe_client(
        api_key,
        confirmed_fixed_probe=confirmed_fixed_probe,
    )
    started = time.monotonic()
    try:
        from embedding_provider import (
            _embedding_response_reports_truncation,
            _gemini_embed_options,
            _gemini_embedding_content,
            _validated_vector,
            validate_gemini_embedding_2_input_tokens,
        )
        from google.genai import types

        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": model_id,
            "output_dimensionality": output_dimensionality,
        }
        contents = [
            _gemini_embedding_content(
                "TranslatorAI synthetic embedding probe.",
                "document",
            )
        ]
        try:
            input_tokens = validate_gemini_embedding_2_input_tokens(
                client,
                contents,
            )
        except RuntimeError as exc:
            status_code = getattr(exc, "status_code", None)
            if isinstance(status_code, int) and not isinstance(status_code, bool):
                provider_error = _google_probe_error(
                    "Embedding countTokens",
                    exc,
                )
                status_label = (
                    f" (HTTP {provider_error.status_code})"
                    if provider_error.status_code is not None
                    else ""
                )
                raise ApiProbeError(
                    provider_error.category,
                    "Gemini Embedding 2 countTokens preflight failed"
                    f"{status_label}; "
                    "no embedding request was sent.",
                    status_code=provider_error.status_code,
                ) from None
            raise ApiProbeError(
                "token_preflight",
                "Gemini Embedding 2 token preflight failed; "
                "no embedding request was sent.",
            ) from None
        try:
            response = client.models.embed_content(
                model=model_id,
                contents=contents,
                **_gemini_embed_options(config, types),
            )
        except Exception as exc:
            raise _google_probe_error("Embedding", exc) from None
    finally:
        _close_google_probe_client(client)

    embeddings = getattr(response, "embeddings", None)
    if _embedding_response_reports_truncation(response):
        raise ApiProbeError(
            "truncated",
            "Gemini Embedding API 报告输入已截断；未接受返回向量。",
        )
    if not isinstance(embeddings, list) or len(embeddings) != 1:
        raise ApiProbeError(
            "invalid_response",
            "Gemini Embedding API 未返回一个有效的 synthetic 向量。",
        )
    try:
        vector = _validated_vector(getattr(embeddings[0], "values", None))
    except RuntimeError:
        raise ApiProbeError(
            "invalid_response",
            "Gemini Embedding API 未返回一个有效的 synthetic 向量。",
        ) from None
    if (
        output_dimensionality is not None
        and len(vector) != output_dimensionality
    ):
        raise ApiProbeError(
            "invalid_response",
            "Gemini Embedding 返回维度与已保存配置不一致。",
        )

    return ApiProbeResult(
        request_id=None,
        response_model=model_id,
        prompt_tokens=input_tokens,
        completion_tokens=None,
        latency_ms=max(0, int((time.monotonic() - started) * 1000)),
        vector_dimensions=len(vector),
    )
