"""Shared embedding adapter and vector identity for translation-memory data."""

import hashlib
import json
import math
import os
import re
import urllib.request

from utils import parse_api_timeout, require_provider_data_authorized


GEMINI_EMBEDDING_MODEL = "gemini-embedding-2"
GEMINI_EMBEDDING_TASK = "gemini-embedding-2-search-v1"
GEMINI_EMBEDDING_MAX_INPUT_TOKENS = 8192
GEMINI_EMBEDDING_MIN_OUTPUT_DIMENSIONALITY = 128
GEMINI_EMBEDDING_MAX_OUTPUT_DIMENSIONALITY = 3072
GEMINI_EMBEDDING_RECOMMENDED_OUTPUT_DIMENSIONALITIES = frozenset(
    {768, 1536, 3072}
)
_IDENTITY_V1_FIELDS = {
    "schema_version",
    "provider",
    "protocol",
    "model",
    "task_type",
    "dimensions",
}
_IDENTITY_V2_FIELDS = _IDENTITY_V1_FIELDS | {"endpoint_sha256"}
_PROVIDER_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
_GOOGLE_DATA_TIERS = {"paid", "free_approved", "unknown"}


def is_valid_gemini_embedding_dimensionality(value) -> bool:
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and GEMINI_EMBEDDING_MIN_OUTPUT_DIMENSIONALITY
        <= value
        <= GEMINI_EMBEDDING_MAX_OUTPUT_DIMENSIONALITY
    )


def _validated_vector(values) -> list[float]:
    if (
        not isinstance(values, list)
        or not values
        or any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not _is_finite(value)
            for value in values
        )
    ):
        raise RuntimeError("Embedding response contains an invalid vector.")
    return [float(value) for value in values]


def _field(value, name):
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def _embedding_response_reports_truncation(response) -> bool:
    if _field(response, "truncated") is True:
        return True

    embeddings = _field(response, "embeddings")
    if isinstance(embeddings, list):
        if any(
            _field(_field(item, "statistics"), "truncated") is True
            for item in embeddings
        ):
            return True

    embedding = _field(response, "embedding")
    return _field(_field(embedding, "statistics"), "truncated") is True


def _is_finite(value) -> bool:
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


def _default_embedding_config() -> dict:
    return {
        "provider": "gemini",
        "protocol": "google-genai",
        "model": GEMINI_EMBEDDING_MODEL,
        "google_data_tier": os.environ.get(
            "TRANSLATORAI_GEMINI_DATA_TIER",
            "unknown",
        ),
    }


def _active_embedding_config() -> dict:
    raw = os.environ.get("TRANSLATORAI_EMBEDDING_CONFIG")
    if not raw:
        config = _default_embedding_config()
        if config["google_data_tier"] not in _GOOGLE_DATA_TIERS:
            raise ValueError("Google Gemini data tier is invalid.")
        return config
    try:
        config = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("TRANSLATORAI_EMBEDDING_CONFIG must be valid JSON.") from exc
    if not isinstance(config, dict):
        raise ValueError("TRANSLATORAI_EMBEDDING_CONFIG must be an object.")
    protocol = config.get("protocol")
    if protocol == "google-genai":
        expected = {"provider", "protocol", "model"}
        optional_data_tier = True
    elif protocol == "openai-compatible":
        expected = {"provider", "protocol", "model", "base_url"}
        if "allow_insecure_http" in config:
            expected.add("allow_insecure_http")
        optional_data_tier = False
    else:
        expected = set()
        optional_data_tier = False
    optional_output_dimensionality = (
        protocol == "google-genai"
        and config.get("model") == GEMINI_EMBEDDING_MODEL
    )
    origin_fields = {
        "model_origin_class",
        "model_producer",
        "model_origin_evidence",
        "model_origin_verified_at",
    }
    configured_origin_fields = set(config) & origin_fields
    expected_field_sets = {
        frozenset(expected),
        frozenset(expected | origin_fields),
    }
    if optional_data_tier:
        expected_field_sets |= {
            frozenset(expected | {"google_data_tier"}),
            frozenset(expected | origin_fields | {"google_data_tier"}),
        }
    if optional_output_dimensionality:
        expected_field_sets |= {
            frozenset(fields | {"output_dimensionality"})
            for fields in tuple(expected_field_sets)
        }
    if (
        not expected
        or frozenset(config) not in expected_field_sets
        or not isinstance(config.get("provider"), str)
        or not _PROVIDER_ID.fullmatch(config["provider"])
        or not isinstance(config.get("model"), str)
        or not config["model"]
        or config["model"] != config["model"].strip()
        or len(config["model"]) > 256
        or any(
            ord(character) < 0x20 or ord(character) == 0x7F
            for character in config["model"]
        )
        or (configured_origin_fields and configured_origin_fields != origin_fields)
        or (
            optional_data_tier
            and config.get("google_data_tier", "unknown")
            not in _GOOGLE_DATA_TIERS
        )
        or (
            optional_output_dimensionality
            and "output_dimensionality" in config
            and config["output_dimensionality"] is not None
            and not is_valid_gemini_embedding_dimensionality(
                config["output_dimensionality"]
            )
        )
        or (
            not optional_output_dimensionality
            and "output_dimensionality" in config
        )
    ):
        raise ValueError("Embedding provider configuration is invalid.")
    if configured_origin_fields:
        from api_pool import _model_origin

        _model_origin(config)
    if protocol == "google-genai" and config["provider"].lower() != "gemini":
        raise ValueError("Google GenAI embedding provider must be gemini.")
    if protocol == "google-genai":
        config.setdefault("google_data_tier", "unknown")
    if protocol == "openai-compatible":
        if (
            config["provider"].lower() == "gemini"
            or config["provider"].lower().startswith("pool-")
        ):
            raise ValueError("OpenAI-compatible embedding provider ID is invalid.")
        allow_insecure_http = config.get("allow_insecure_http", False)
        if not isinstance(allow_insecure_http, bool):
            raise ValueError("Embedding HTTP transport authorization must be boolean.")
        from pipeline import validate_provider_base_url

        config["base_url"] = validate_provider_base_url(
            config["base_url"],
            allow_insecure_http=allow_insecure_http,
        )
    return config


def embedding_identity_for_vector(values, config=None) -> dict:
    vector = _validated_vector(values)
    config = _active_embedding_config() if config is None else config
    identity = {
        "schema_version": 1 if config["protocol"] == "google-genai" else 2,
        "provider": config["provider"].lower(),
        "protocol": config["protocol"],
        "model": config["model"],
        "task_type": (
            GEMINI_EMBEDDING_TASK
            if config["protocol"] == "google-genai"
            and config["model"] == GEMINI_EMBEDDING_MODEL
            else "default"
        ),
        "dimensions": len(vector),
    }
    if config["protocol"] == "openai-compatible":
        endpoint = config["base_url"].rstrip("/")
        identity["endpoint_sha256"] = hashlib.sha256(
            endpoint.encode("utf-8")
        ).hexdigest()
    return identity


def is_compatible_embedding(values, identity, config=None) -> bool:
    try:
        vector = _validated_vector(values)
        if not isinstance(identity, dict) or frozenset(identity) not in {
            frozenset(_IDENTITY_V1_FIELDS),
            frozenset(_IDENTITY_V2_FIELDS),
        }:
            return False
        if (
            isinstance(identity["schema_version"], bool)
            or not isinstance(identity["schema_version"], int)
            or isinstance(identity["dimensions"], bool)
            or not isinstance(identity["dimensions"], int)
            or any(
                not isinstance(identity[field], str)
                for field in ("provider", "protocol", "model", "task_type")
            )
        ):
            return False
        return identity == embedding_identity_for_vector(vector, config)
    except (TypeError, ValueError, RuntimeError):
        return False


def validate_embedding_request(
    *,
    input_role="document",
    provider_data_policy=None,
    require_api_key=False,
    resolve_api_key=True,
) -> dict:
    """Validate the active embedding route before a caller records send intent."""
    if input_role not in {"document", "query"}:
        raise ValueError("Embedding input_role must be document or query.")
    if not isinstance(require_api_key, bool):
        raise ValueError("Embedding API key requirement must be boolean.")
    if not isinstance(resolve_api_key, bool):
        raise ValueError("Embedding API key resolution option must be boolean.")

    config = _active_embedding_config()
    provider_id = config["provider"].lower()
    mock_port = os.environ.get("MOCK_SERVER_PORT")
    require_provider_data_authorized(
        provider_id,
        {"source_text"},
        provider_data_policy,
        model_id=config["model"],
    )
    if (
        config["protocol"] == "google-genai"
        and not mock_port
        and config["google_data_tier"] not in {"paid", "free_approved"}
    ):
        raise RuntimeError(
            "Google Gemini API data tier is unknown; configure the Google "
            "AI Studio data tier before sending text."
        )

    configured = bool(os.environ.get("TRANSLATORAI_EMBEDDING_CONFIG"))
    api_key = (
        os.environ.get("TRANSLATORAI_EMBEDDING_KEY")
        if configured
        else os.environ.get("GEMINI_API_KEY")
    )
    if configured and not api_key and resolve_api_key:
        from api_pool_runtime import get_runtime_profile_credential

        api_key = get_runtime_profile_credential("embedding")
    if configured and resolve_api_key and not api_key:
        raise RuntimeError("Configured embedding API key is missing.")
    if (
        config["protocol"] == "openai-compatible"
        and not api_key
        and not mock_port
        and resolve_api_key
    ):
        raise RuntimeError("Configured embedding API key is missing.")
    if require_api_key and resolve_api_key and not api_key and not mock_port:
        raise RuntimeError("An embedding API key is required.")
    return config


def generate_embeddings(
    texts: list[str],
    *,
    input_role: str = "document",
    batch_size: int = 50,
    api_timeout: float = 10.0,
    provider_data_policy=None,
    require_api_key: bool = False,
) -> tuple[list[list[float]], dict | None]:
    """Generate one consistent vector per input text using the active provider."""
    if not isinstance(texts, list) or any(not isinstance(text, str) for text in texts):
        raise ValueError("Embedding input must be a list of strings.")
    if input_role not in {"document", "query"}:
        raise ValueError("Embedding input_role must be document or query.")
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size <= 0:
        raise ValueError("batch_size must be greater than zero.")
    if not texts:
        return [], None

    config = validate_embedding_request(
        input_role=input_role,
        provider_data_policy=provider_data_policy,
        require_api_key=require_api_key,
        resolve_api_key=False,
    )
    from outbound_content_safety import require_outbound_content_safety

    require_outbound_content_safety(
        {
            "model": config["model"],
            "protocol": config["protocol"],
            "input_role": input_role,
            "texts": texts,
        },
        operation="embedding_provider_request",
    )
    provider_id = config["provider"].lower()
    mock_port = os.environ.get("MOCK_SERVER_PORT")
    timeout = parse_api_timeout(api_timeout)
    configured = bool(os.environ.get("TRANSLATORAI_EMBEDDING_CONFIG"))
    api_key = (
        os.environ.get("TRANSLATORAI_EMBEDDING_KEY")
        if configured
        else os.environ.get("GEMINI_API_KEY")
    )
    if configured and not api_key:
        from api_pool_runtime import get_runtime_profile_credential

        api_key = get_runtime_profile_credential("embedding")
    if configured and not api_key:
        raise RuntimeError("Configured embedding API key is missing.")
    if (
        config["protocol"] == "openai-compatible"
        and not api_key
        and not mock_port
    ):
        raise RuntimeError("Configured embedding API key is missing.")
    if require_api_key and not api_key and not mock_port:
        raise RuntimeError("An embedding API key is required.")

    if config["protocol"] == "google-genai":
        if mock_port:
            vectors = _generate_mock_embeddings(
                texts,
                batch_size,
                timeout,
                mock_port,
                config["model"],
                input_role,
            )
        else:
            from google import genai
            from google.genai import types

            from outbound_content_safety import guarded_httpx2_sync_client

            client_options = {
                "http_options": types.HttpOptions(
                    api_version="v1beta",
                    timeout=int(timeout * 1000),
                    retry_options=types.HttpRetryOptions(attempts=1),
                    httpx_client=guarded_httpx2_sync_client(
                        timeout=timeout,
                    ),
                ),
            }
            if api_key:
                client_options["api_key"] = api_key
            client = genai.Client(**client_options)
            vectors = []
            try:
                if config["model"] == GEMINI_EMBEDDING_MODEL:
                    for start in range(0, len(texts), batch_size):
                        batch = texts[start:start + batch_size]
                        contents = [
                            _gemini_embedding_content(text, input_role)
                            for text in batch
                        ]
                        validate_gemini_embedding_2_input_tokens(
                            client,
                            contents,
                        )
                        response = client.models.embed_content(
                            model=config["model"],
                            contents=contents,
                            **_gemini_embed_options(config, types),
                        )
                        if _embedding_response_reports_truncation(response):
                            raise RuntimeError(
                                "Embedding provider reported a truncated input."
                            )
                        response_items = getattr(response, "embeddings", None)
                        if (
                            not isinstance(response_items, list)
                            or len(response_items) != len(batch)
                        ):
                            raise RuntimeError(
                                "Embedding response count did not match the "
                                "Gemini Embedding 2 content batch."
                            )
                        vectors.extend(
                            _validated_vector(getattr(item, "values", None))
                            for item in response_items
                        )
                else:
                    for start in range(0, len(texts), batch_size):
                        batch = texts[start:start + batch_size]
                        response = client.models.embed_content(
                            model=config["model"],
                            contents=batch,
                        )
                        if _embedding_response_reports_truncation(response):
                            raise RuntimeError(
                                "Embedding provider reported a truncated input."
                            )
                        response_items = getattr(response, "embeddings", None)
                        if (
                            not isinstance(response_items, list)
                            or len(response_items) != len(batch)
                        ):
                            raise RuntimeError(
                                "Embedding response count did not match the input batch."
                            )
                        vectors.extend(
                            _validated_vector(getattr(item, "values", None))
                            for item in response_items
                        )
            finally:
                close = getattr(client, "close", None)
                if callable(close):
                    close()
    else:
        if mock_port:
            raise RuntimeError(
                "OpenAI-compatible embeddings are not served by the local mock endpoint."
            )
        if not api_key:
            raise RuntimeError("Configured embedding API key is missing.")
        from outbound_content_safety import guarded_httpx2_sync_client
        from openai import OpenAI

        client = OpenAI(
            api_key=api_key,
            base_url=config["base_url"],
            timeout=timeout,
            max_retries=0,
            http_client=guarded_httpx2_sync_client(timeout=timeout),
        )
        vectors = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start:start + batch_size]
            response = client.embeddings.create(
                model=config["model"],
                input=batch,
                encoding_format="float",
            )
            response_items = getattr(response, "data", None)
            if not isinstance(response_items, list) or len(response_items) != len(batch):
                raise RuntimeError(
                    "Embedding response count did not match the input batch."
                )
            indexed = []
            for item in response_items:
                index = getattr(item, "index", None)
                if isinstance(index, bool) or not isinstance(index, int):
                    raise RuntimeError("Embedding response index was invalid.")
                indexed.append(
                    (index, _validated_vector(getattr(item, "embedding", None)))
                )
            indexed.sort(key=lambda item: item[0])
            if [index for index, _ in indexed] != list(range(len(batch))):
                raise RuntimeError("Embedding response indices were inconsistent.")
            vectors.extend(vector for _, vector in indexed)

    dimensions = {len(vector) for vector in vectors}
    if len(vectors) != len(texts) or len(dimensions) != 1:
        raise RuntimeError("Embedding response dimensions were inconsistent.")
    requested_dimensions = config.get("output_dimensionality")
    if (
        requested_dimensions is not None
        and dimensions != {requested_dimensions}
    ):
        raise RuntimeError(
            "Embedding response dimensions did not match the requested "
            "output dimensionality."
        )
    return vectors, embedding_identity_for_vector(vectors[0], config)


def _generate_mock_embeddings(
    texts: list[str],
    batch_size: int,
    timeout: float,
    mock_port: str,
    model: str,
    input_role: str,
) -> list[list[float]]:
    vectors = []
    batches = [
        texts[start:start + batch_size]
        for start in range(0, len(texts), batch_size)
    ]
    for batch in batches:
        contents = (
            [_gemini_embedding_content(text, input_role) for text in batch]
            if model == GEMINI_EMBEDDING_MODEL
            else batch
        )
        payload = {
            "model": model,
            "contents": contents,
        }
        request = urllib.request.Request(
            f"http://127.0.0.1:{mock_port}/gemini/embedContent",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except Exception:
            raise RuntimeError("Mock embedding request failed.") from None

        if _embedding_response_reports_truncation(result):
            raise RuntimeError(
                "Mock embedding provider reported a truncated input."
            )
        response_items = result.get("embeddings") if isinstance(result, dict) else None
        if isinstance(response_items, list):
            if len(response_items) != len(batch):
                raise RuntimeError(
                    "Mock embedding response count did not match the input batch."
                )
            vectors.extend(
                _validated_vector(item.get("values") if isinstance(item, dict) else None)
                for item in response_items
            )
            continue

        single_embedding = (
            result.get("embedding") if isinstance(result, dict) else None
        )
        single = (
            single_embedding.get("values")
            if isinstance(single_embedding, dict)
            else None
        )
        vector = _validated_vector(single)
        if len(batch) != 1:
            raise RuntimeError(
                "Mock embedding response did not return one vector per content."
            )
        vectors.extend([vector] * len(batch))
    return vectors


def _gemini_embedding_content(text: str, input_role: str) -> dict:
    if input_role == "query":
        formatted_text = f"task: search result | query: {text}"
    else:
        formatted_text = f"title: none | text: {text}"
    return {
        "role": "user",
        "parts": [{"text": formatted_text}],
    }


class GeminiEmbeddingTokenPreflightError(RuntimeError):
    def __init__(self, message, *, status_code=None):
        self.status_code = status_code
        super().__init__(message)


def validate_gemini_embedding_2_input_tokens(client, contents) -> int:
    """Reject inputs that may be silently truncated by the Developer API."""
    if not isinstance(contents, list) or not contents:
        raise ValueError("Gemini Embedding 2 token preflight input is invalid.")
    models = getattr(client, "models", None)
    count_tokens = getattr(models, "count_tokens", None)
    if not callable(count_tokens):
        raise RuntimeError(
            "Gemini Embedding 2 token preflight is unavailable."
        )

    def validate_batch(batch):
        try:
            response = count_tokens(
                model=GEMINI_EMBEDDING_MODEL,
                contents=batch,
            )
        except Exception as exc:
            status_code = getattr(exc, "status_code", None)
            if (
                isinstance(status_code, bool)
                or not isinstance(status_code, int)
                or not 100 <= status_code <= 599
            ):
                status_code = getattr(
                    getattr(exc, "response", None),
                    "status_code",
                    None,
                )
            if (
                isinstance(status_code, bool)
                or not isinstance(status_code, int)
                or not 100 <= status_code <= 599
            ):
                status_code = getattr(exc, "code", None)
            if (
                isinstance(status_code, bool)
                or not isinstance(status_code, int)
                or not 100 <= status_code <= 599
            ):
                status_code = None
            raise GeminiEmbeddingTokenPreflightError(
                "Gemini Embedding 2 token preflight failed; no embedding "
                "request was sent.",
                status_code=status_code,
            ) from None
        token_count = _field(response, "total_tokens")
        if (
            isinstance(token_count, bool)
            or not isinstance(token_count, int)
            or token_count < 0
        ):
            raise RuntimeError(
                "Gemini Embedding 2 token preflight returned an invalid count."
            )
        if token_count <= GEMINI_EMBEDDING_MAX_INPUT_TOKENS:
            return token_count
        if len(batch) == 1:
            raise RuntimeError(
                "Gemini Embedding 2 input exceeds the 8192-token limit."
            )
        midpoint = len(batch) // 2
        validate_batch(batch[:midpoint])
        validate_batch(batch[midpoint:])
        return token_count

    return validate_batch(contents)


def _gemini_embed_options(config: dict, sdk_types) -> dict:
    dimensions = config.get("output_dimensionality")
    if dimensions is None:
        return {}
    return {
        "config": sdk_types.EmbedContentConfig(
            output_dimensionality=dimensions,
        )
    }
