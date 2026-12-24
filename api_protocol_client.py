"""Async adapter for non-Chat API-pool generation protocols."""

import asyncio
import json
import re
from types import SimpleNamespace

import aiohttp

from api_protocols import (
    SUPPORTED_GENERATION_PROTOCOLS,
    build_generation_request,
    generation_endpoint,
    parse_generation_response,
    protocol_headers,
)


_MAX_RESPONSE_BYTES = 16 * 1024 * 1024
_RESPONSE_READ_CHUNK_BYTES = 64 * 1024
# Generation POSTs do not share a cross-provider idempotency contract.
_DEFAULT_RETRIES = 0
_OPERATION = re.compile(r"[a-z][a-z0-9_.-]{0,63}\Z")


class ApiProtocolConnectionError(RuntimeError):
    retryable = True

    def __init__(self):
        super().__init__("Provider connection failed.")


class ApiProtocolStatusError(RuntimeError):
    def __init__(self, status_code):
        self.status_code = status_code
        self.retryable = status_code in {408, 429} or status_code >= 500
        super().__init__(f"Provider request failed with HTTP {status_code}.")


class ApiProtocolResponseError(RuntimeError):
    def __init__(self, message):
        super().__init__(message)


class _ChatCompletions:
    def __init__(self, client):
        self._client = client

    async def create(self, **kwargs):
        return await self._client.create(**kwargs)


class ApiProtocolClient:
    """Expose the project's existing ``client.chat.completions.create`` shape."""

    def __init__(
        self,
        *,
        base_url,
        api_key,
        protocol,
        timeout,
        max_retries=None,
        allow_chat_protocol=False,
        operation="provider_protocol_request",
    ):
        if protocol not in SUPPORTED_GENERATION_PROTOCOLS:
            raise ValueError("Unsupported generation protocol.")
        if not isinstance(allow_chat_protocol, bool):
            raise ValueError("allow_chat_protocol must be a boolean.")
        if protocol == "openai-compatible-chat" and not allow_chat_protocol:
            raise ValueError("Chat Completions uses the OpenAI SDK client.")
        if not isinstance(operation, str) or not _OPERATION.fullmatch(operation):
            raise ValueError("operation is invalid.")
        self.base_url = base_url
        self.api_key = api_key
        self.protocol = protocol
        self.operation = operation
        self.timeout = timeout
        self.max_retries = (
            _DEFAULT_RETRIES if max_retries is None else max_retries
        )
        if (
            isinstance(self.max_retries, bool)
            or not isinstance(self.max_retries, int)
            or self.max_retries < 0
        ):
            raise ValueError("max_retries must be a non-negative integer.")
        self.chat = SimpleNamespace(
            completions=_ChatCompletions(self),
        )

    async def create(self, **kwargs):
        if kwargs.get("stream"):
            raise ValueError("Streaming is not supported by the API-pool adapter.")
        request_keys = {
            "model",
            "messages",
            "temperature",
            "top_p",
            "max_tokens",
            "response_format",
            "response_schema",
            "native_reasoning_effort",
        }
        unknown = set(kwargs) - request_keys
        if unknown:
            raise ValueError("Unsupported generation request options.")
        try:
            payload = build_generation_request(
                self.protocol,
                model=kwargs["model"],
                messages=kwargs["messages"],
                temperature=kwargs.get("temperature"),
                top_p=kwargs.get("top_p"),
                max_tokens=kwargs.get("max_tokens"),
                response_format=kwargs.get("response_format"),
                response_schema=kwargs.get("response_schema"),
                native_reasoning_effort=kwargs.get("native_reasoning_effort"),
            )
            endpoint = generation_endpoint(self.base_url, self.protocol)
            headers = protocol_headers(self.protocol, self.api_key)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Generation request does not match the selected protocol.") from exc

        for attempt in range(self.max_retries + 1):
            try:
                decoded = await self._request_json(endpoint, headers, payload)
                try:
                    return parse_generation_response(self.protocol, decoded)
                except ValueError:
                    raise ApiProtocolResponseError(
                        "Provider returned an invalid or unsupported text response."
                    ) from None
            except ApiProtocolStatusError as exc:
                if not exc.retryable or attempt >= self.max_retries:
                    raise
            except ApiProtocolConnectionError:
                if attempt >= self.max_retries:
                    raise
            await asyncio.sleep(min(0.25 * (2**attempt), 2.0))

        raise ApiProtocolConnectionError()

    async def _request_json(self, endpoint, headers, payload):
        from outbound_content_safety import require_outbound_network_safety

        body = json.dumps(
            payload,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        require_outbound_network_safety(
            body,
            endpoint=endpoint,
            operation=self.operation,
        )
        request_headers = dict(headers)
        if not any(name.lower() == "content-type" for name in request_headers):
            request_headers["Content-Type"] = "application/json"
        timeout = aiohttp.ClientTimeout(total=self.timeout)
        try:
            async with aiohttp.ClientSession(
                timeout=timeout,
                trust_env=True,
            ) as session:
                async with session.post(
                    endpoint,
                    data=body,
                    headers=request_headers,
                    allow_redirects=False,
                ) as response:
                    if 300 <= response.status < 400:
                        raise ApiProtocolStatusError(response.status)
                    if response.status >= 400:
                        raise ApiProtocolStatusError(response.status)
                    if (
                        response.content_length is not None
                        and response.content_length > _MAX_RESPONSE_BYTES
                    ):
                        raise ApiProtocolResponseError(
                            "Provider response exceeded the configured size limit."
                        )
                    body_chunks = []
                    body_size = 0
                    async for chunk in response.content.iter_chunked(
                        _RESPONSE_READ_CHUNK_BYTES
                    ):
                        body_size += len(chunk)
                        if body_size > _MAX_RESPONSE_BYTES:
                            raise ApiProtocolResponseError(
                                "Provider response exceeded the configured size limit."
                            )
                        body_chunks.append(chunk)
                    body = b"".join(body_chunks)
        except ApiProtocolStatusError:
            raise
        except ApiProtocolResponseError:
            raise
        except (asyncio.TimeoutError, aiohttp.ClientError, OSError):
            raise ApiProtocolConnectionError() from None

        try:
            decoded = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ApiProtocolResponseError(
                "Provider did not return valid UTF-8 JSON."
            ) from None
        if not isinstance(decoded, dict):
            raise ApiProtocolResponseError(
                "Provider returned an invalid response structure."
            )
        return decoded
