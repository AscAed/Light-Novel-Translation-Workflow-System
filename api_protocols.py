"""Shared protocol contracts for API-pool text generation."""

from types import SimpleNamespace
from urllib.parse import urlsplit, urlunsplit


DEFAULT_GENERATION_PROTOCOL = "openai-compatible-chat"
SUPPORTED_GENERATION_PROTOCOLS = (
    "openai-compatible-chat",
    "openai-responses",
    "anthropic-messages",
    "google-interactions",
)
GENERATION_PROTOCOL_LABELS = {
    "openai-compatible-chat": "OpenAI-compatible Chat Completions",
    "openai-responses": "OpenAI Responses",
    "anthropic-messages": "Anthropic Messages",
    "google-interactions": "Google Gemini Interactions",
}
ANTHROPIC_API_VERSION = "2026-10-21"
_GENERATE_SUFFIXES = {
    "openai-compatible-chat": "/chat/completions",
    "openai-responses": "/responses",
    "anthropic-messages": "/messages",
    "google-interactions": "/interactions",
}
_GOOGLE_THINKING_LEVELS = {
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
}


def _replace_path(base_url, path):
    parts = urlsplit(base_url)
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def _append_path(base_url, suffix):
    parts = urlsplit(base_url)
    path = parts.path.rstrip("/") + suffix
    return _replace_path(base_url, path)


def generation_endpoint(base_url, protocol):
    if protocol not in SUPPORTED_GENERATION_PROTOCOLS:
        raise ValueError("Unsupported generation protocol.")
    parts = urlsplit(base_url)
    path = parts.path.rstrip("/")
    lower_path = path.lower()

    suffix = _GENERATE_SUFFIXES[protocol]
    if protocol == "openai-compatible-chat":
        if lower_path.endswith("/chat/completions"):
            return base_url.rstrip("/")
        return _append_path(base_url, suffix)
    if protocol == "openai-responses":
        if lower_path.endswith("/responses"):
            return base_url.rstrip("/")
        if lower_path.endswith("/chat/completions"):
            path = path[: -len("/chat/completions")]
            return _replace_path(base_url, path + suffix)
        return _append_path(base_url, suffix)
    if protocol == "anthropic-messages":
        if lower_path.endswith("/v1/messages") or lower_path.endswith("/anthropic"):
            return base_url.rstrip("/")
        if lower_path.endswith("/messages"):
            return base_url.rstrip("/")
        if lower_path.endswith("/v1"):
            return _append_path(base_url, suffix)
        return _append_path(base_url, "/v1/messages")

    if lower_path.endswith("/interactions"):
        return base_url.rstrip("/")
    if lower_path.endswith("/v1") or lower_path.endswith("/v1beta"):
        return _append_path(base_url, suffix)
    if lower_path.endswith("/v1/models"):
        return _replace_path(base_url, path[: -len("/models")] + suffix)
    if lower_path.endswith("/v1beta/models"):
        return _replace_path(base_url, path[: -len("/models")] + suffix)
    return _append_path(base_url, "/v1/interactions")


def models_endpoint(base_url, protocol):
    if protocol not in SUPPORTED_GENERATION_PROTOCOLS:
        raise ValueError("Unsupported generation protocol.")
    parts = urlsplit(base_url)
    path = parts.path.rstrip("/")
    lower_path = path.lower()

    if lower_path.endswith("/models"):
        return base_url.rstrip("/")
    operation_suffixes = (
        "/chat/completions",
        "/responses",
        "/v1/messages",
        "/messages",
        "/anthropic",
        "/interactions",
    )
    for suffix in operation_suffixes:
        if lower_path.endswith(suffix):
            path = path[: -len(suffix)]
            lower_path = path.lower()
            break
    if protocol == "anthropic-messages":
        if lower_path.endswith("/v1"):
            return _replace_path(base_url, path + "/models")
        return _replace_path(base_url, path + "/v1/models")
    if protocol == "google-interactions":
        if lower_path.endswith("/v1beta"):
            return _replace_path(base_url, path + "/models")
        if lower_path.endswith("/v1"):
            path = path[: -len("/v1")]
        return _replace_path(base_url, path + "/v1beta/models")
    if lower_path.endswith("/v1"):
        return _replace_path(base_url, path + "/models")
    return _replace_path(base_url, path + "/v1/models")


def protocol_headers(protocol, api_key):
    headers = {"Accept": "application/json"}
    if protocol == "anthropic-messages":
        headers.update(
            {
                "x-api-key": api_key,
                "anthropic-version": ANTHROPIC_API_VERSION,
            }
        )
    elif protocol == "google-interactions":
        headers["x-goog-api-key"] = api_key
    elif protocol in {"openai-compatible-chat", "openai-responses"}:
        headers["Authorization"] = f"Bearer {api_key}"
    else:
        raise ValueError("Unsupported generation protocol.")
    return headers


def _split_messages(messages):
    if not isinstance(messages, (list, tuple)) or not messages:
        raise ValueError("At least one text message is required.")
    system_parts = []
    conversation = []
    for item in messages:
        if not isinstance(item, dict):
            raise ValueError("Unsupported message shape.")
        role = item.get("role")
        content = item.get("content")
        if role not in {"system", "developer", "user", "assistant"}:
            raise ValueError("This workflow only supports text conversation roles.")
        if not isinstance(content, str):
            raise ValueError("This workflow only supports text message content.")
        if role in {"system", "developer"}:
            system_parts.append(content)
        else:
            conversation.append({"role": role, "content": content})
    if not conversation:
        raise ValueError("At least one user or assistant message is required.")
    return "\n\n".join(system_parts), conversation


def build_generation_request(
    protocol,
    *,
    model,
    messages,
    temperature=None,
    top_p=None,
    max_tokens=None,
    response_format=None,
    response_schema=None,
    native_reasoning_effort=None,
):
    if protocol not in SUPPORTED_GENERATION_PROTOCOLS:
        raise ValueError("Unsupported generation protocol.")
    if native_reasoning_effort is not None and (
        not isinstance(native_reasoning_effort, str)
        or not native_reasoning_effort
        or native_reasoning_effort != native_reasoning_effort.strip()
        or len(native_reasoning_effort) > 32
        or not native_reasoning_effort.isascii()
        or any(
            not (character.isalnum() or character in "_-")
            for character in native_reasoning_effort
        )
    ):
        raise ValueError("Native reasoning effort must be a short provider value.")
    if (
        protocol == "google-interactions"
        and native_reasoning_effort is not None
        and native_reasoning_effort not in _GOOGLE_THINKING_LEVELS
    ):
        raise ValueError("Google thinking level is not supported.")
    system_instruction, conversation = _split_messages(messages)
    json_mode = (
        isinstance(response_format, dict)
        and response_format.get("type") == "json_object"
    )

    if protocol == "openai-compatible-chat":
        payload = {"model": model, "messages": list(messages)}
        if temperature is not None:
            payload["temperature"] = temperature
        if top_p is not None:
            payload["top_p"] = top_p
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if response_format is not None:
            payload["response_format"] = response_format
        if native_reasoning_effort is not None:
            payload["reasoning_effort"] = native_reasoning_effort
        return payload

    if protocol == "openai-responses":
        payload = {
            "model": model,
            "input": conversation,
        }
        if system_instruction:
            payload["instructions"] = system_instruction
        if temperature is not None:
            payload["temperature"] = temperature
        if top_p is not None:
            payload["top_p"] = top_p
        if max_tokens is not None:
            payload["max_output_tokens"] = max_tokens
        if native_reasoning_effort is not None:
            payload["reasoning"] = {"effort": native_reasoning_effort}
        if json_mode and isinstance(response_schema, dict):
            payload["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": "translation_response",
                    "strict": True,
                    "schema": response_schema,
                }
            }
        elif json_mode:
            payload["text"] = {"format": {"type": "json_object"}}
        return payload

    if protocol == "anthropic-messages":
        payload = {
            "model": model,
            "messages": conversation,
            "max_tokens": max_tokens or 4096,
        }
        if system_instruction:
            payload["system"] = system_instruction
        if json_mode and not response_schema:
            payload["system"] = (
                (system_instruction + "\n\n") if system_instruction else ""
            ) + "Return one valid JSON object and no surrounding Markdown."
        elif json_mode and isinstance(response_schema, dict):
            payload["output_config"] = {
                "format": {
                    "type": "json_schema",
                    "schema": response_schema,
                }
            }
        if native_reasoning_effort is not None:
            payload.setdefault("output_config", {})["effort"] = (
                native_reasoning_effort
            )
        return payload

    input_steps = []
    for message in conversation:
        step_type = "user_input" if message["role"] == "user" else "model_output"
        input_steps.append(
            {
                "type": step_type,
                "content": [{"type": "text", "text": message["content"]}],
            }
        )
    payload = {
        "model": model,
        "input": input_steps,
        "store": False,
    }
    if system_instruction:
        payload["system_instruction"] = system_instruction
    generation_config = {}
    if temperature is not None:
        generation_config["temperature"] = temperature
    if top_p is not None:
        generation_config["top_p"] = top_p
    if max_tokens is not None:
        generation_config["max_output_tokens"] = max_tokens
    if native_reasoning_effort is not None:
        generation_config["thinking_level"] = native_reasoning_effort
    if generation_config:
        payload["generation_config"] = generation_config
    if json_mode:
        payload["response_format"] = {
            "type": "text",
            "mime_type": "application/json",
            "schema": response_schema or {"type": "object"},
        }
    return payload


def extract_model_ids(protocol, decoded):
    if not isinstance(decoded, dict):
        return (), False
    if protocol == "google-interactions":
        data = decoded.get("models")
        more = bool(decoded.get("nextPageToken"))
        id_field = "name"
        prefix = "models/"
    else:
        data = decoded.get("data")
        more = bool(decoded.get("has_more"))
        id_field = "id"
        prefix = ""
    if not isinstance(data, list):
        return None, False
    identifiers = []
    seen = set()
    for item in data:
        if not isinstance(item, dict):
            continue
        value = item.get(id_field)
        if not isinstance(value, str):
            continue
        if prefix and value.startswith(prefix):
            value = value[len(prefix):]
        if not value or value != value.strip() or value in seen:
            continue
        if len(value) > 256 or any(
            ord(character) < 0x20 or ord(character) == 0x7F
            for character in value
        ):
            continue
        seen.add(value)
        identifiers.append(value)
    return tuple(identifiers), more


def _text_from_blocks(blocks):
    if not isinstance(blocks, list):
        return "", False
    texts = []
    refused = False
    for block in blocks:
        if not isinstance(block, dict):
            raise ValueError("Provider returned an invalid text block.")
        kind = block.get("type")
        if kind in {"refusal", "safety"}:
            refused = True
            value = block.get("text")
            if isinstance(value, str):
                texts.append(value)
            continue
        if kind in {"text", "output_text"}:
            value = block.get("text")
            if not isinstance(value, str):
                raise ValueError("Provider returned an invalid text block.")
            texts.append(value)
            continue
        if kind in {"thinking", "redacted_thinking", "reasoning"}:
            continue
        raise ValueError("Provider returned an unsupported content block.")
    return "".join(texts), refused


def _complete_finish_reason(reason, complete_reasons, *, refused=False):
    if refused:
        return "content_filter"
    if reason in complete_reasons:
        return "stop"
    raise ValueError("Provider returned an incomplete or unsupported response.")


def _usage_count(usage, *fields):
    if not isinstance(usage, dict):
        return None
    for field in fields:
        value = usage.get(field)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
    return None


def parse_generation_response(protocol, decoded):
    if not isinstance(decoded, dict):
        raise ValueError("Provider returned an invalid response structure.")

    if protocol == "openai-compatible-chat":
        choices = decoded.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ValueError("Provider returned no text choice.")
        choice = choices[0]
        message = choice.get("message")
        if not isinstance(message, dict):
            raise ValueError("Provider returned no message.")
        if message.get("tool_calls") or message.get("function_call"):
            raise ValueError("Provider returned an unsupported tool call.")
        content = message.get("content")
        refusal = message.get("refusal")
        text = content if isinstance(content, str) else ""
        refused = bool(refusal) or choice.get("finish_reason") == "content_filter"
        finish_reason = _complete_finish_reason(
            choice.get("finish_reason"),
            {"stop"},
            refused=refused,
        )
        usage = decoded.get("usage")
        prompt_tokens = _usage_count(usage, "prompt_tokens")
        completion_tokens = _usage_count(usage, "completion_tokens")
    elif protocol == "openai-responses":
        texts = []
        refused = False
        output = decoded.get("output")
        if output is not None and not isinstance(output, list):
            raise ValueError("Provider returned an invalid response output.")
        if isinstance(output, list):
            for item in output:
                if not isinstance(item, dict):
                    raise ValueError("Provider returned an invalid response item.")
                item_type = item.get("type")
                if item_type == "message":
                    text, block_refused = _text_from_blocks(item.get("content"))
                    texts.append(text)
                    refused = refused or block_refused
                elif item_type in {"refusal", "safety"}:
                    refused = True
                    value = item.get("refusal") or item.get("text")
                    if isinstance(value, str):
                        texts.append(value)
                elif item_type != "reasoning":
                    raise ValueError("Provider returned an unsupported response item.")
        if isinstance(decoded.get("output_text"), str):
            text = decoded["output_text"]
        else:
            text = "".join(texts)
        status = decoded.get("status")
        details = decoded.get("incomplete_details")
        if isinstance(details, dict) and details.get("reason") in {
            "content_filter",
            "safety",
        }:
            refused = True
        finish_reason = _complete_finish_reason(
            status,
            {"completed"},
            refused=refused,
        )
        usage = decoded.get("usage")
        prompt_tokens = _usage_count(usage, "input_tokens")
        completion_tokens = _usage_count(usage, "output_tokens")
    elif protocol == "anthropic-messages":
        text, refused = _text_from_blocks(decoded.get("content"))
        stop_reason = decoded.get("stop_reason")
        refused = refused or stop_reason == "refusal"
        finish_reason = _complete_finish_reason(
            stop_reason,
            {"end_turn", "stop_sequence"},
            refused=refused,
        )
        usage = decoded.get("usage")
        prompt_tokens = _usage_count(usage, "input_tokens")
        completion_tokens = _usage_count(usage, "output_tokens")
    else:
        texts = []
        refused = False
        output_text = decoded.get("output_text")
        items = None
        for field in ("steps", "outputs", "output"):
            value = decoded.get(field)
            if value is not None:
                if not isinstance(value, list):
                    raise ValueError("Provider returned an invalid response output.")
                items = value
                break
        if items is not None:
            for item in items:
                if not isinstance(item, dict):
                    raise ValueError("Provider returned an invalid response item.")
                item_type = item.get("type")
                if item_type in {"model_output", "message", "text"}:
                    blocks = item.get("content")
                    if isinstance(item.get("text"), str):
                        texts.append(item["text"])
                    value, block_refused = _text_from_blocks(blocks)
                    texts.append(value)
                    refused = refused or block_refused
                elif item_type in {"refusal", "safety"}:
                    refused = True
                elif item_type not in {"thought", "reasoning"}:
                    raise ValueError("Provider returned an unsupported response item.")
        if isinstance(output_text, str):
            text = output_text
        else:
            text = "".join(texts)
        status = decoded.get("status")
        refused = refused or status in {"blocked", "refused"}
        finish_reason = _complete_finish_reason(
            status,
            {"completed"},
            refused=refused,
        )
        usage = decoded.get("usage")
        prompt_tokens = _usage_count(usage, "input_tokens", "total_input_tokens")
        completion_tokens = _usage_count(
            usage,
            "output_tokens",
            "total_output_tokens",
        )

    if not isinstance(text, str) or not text:
        raise ValueError("Provider returned no text output.")
    return SimpleNamespace(
        id=decoded.get("id"),
        model=decoded.get("model"),
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=text, refusal=None),
                finish_reason=finish_reason,
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=(
                prompt_tokens + completion_tokens
                if prompt_tokens is not None and completion_tokens is not None
                else None
            ),
        ),
    )
