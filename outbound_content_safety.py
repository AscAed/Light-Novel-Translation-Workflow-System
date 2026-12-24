"""Fail-closed API content barriers and local publication checks."""

from __future__ import annotations

import builtins
import hashlib
import ipaddress
import json
import os
import re
from urllib.parse import urlsplit


_TEST_CONTENT_ENV = "TRANSLATORAI_TEST_ALLOW_SYNTHETIC_CONTENT"
_TEST_LOOPBACK_ENV = "TRANSLATORAI_TEST_ALLOW_SYNTHETIC_LOOPBACK"
_OPERATION = re.compile(r"[a-z][a-z0-9_.-]{0,63}\Z")

PROVIDER_SEND_ROUTE_MANIFEST = {
    "api_pool_probe.py": {
        "decisions.create": 1,
        "models.embed_content": 1,
    },
    "embedding_provider.py": {
        "embeddings.create": 1,
        "count_tokens": 1,
        "models.embed_content": 2,
    },
    "gemini_decision.py": {"decisions.create": 2},
    "gemini_embedding_batch.py": {
        "batches.create_embeddings": 1,
        "batches.get": 1,
    },
    "api_l2_held_out_runner.py": {
        "chat.completions.create": 1,
    },
    "metadata_translation_executor.py": {
        "chat.completions.create": 1,
    },
    "pipeline.py": {"chat.completions.create": 2},
    "scripts/auto_extract_knowledge.py": {
        "chat.completions.create": 2,
    },
    "scripts/review_knowledge_candidates.py": {
        "chat.completions.create": 1,
    },
}

PUBLICATION_ROUTE_MANIFEST = (
    ("epub_builder.py", "build_epub_candidate"),
    ("translation_review.py", "publish_reviewed_translation"),
    ("translation_review.py", "publish_reviewed_run"),
    ("story_summary_review.py", "publish_reviewed_summary"),
    ("tm_review.py", "publish_reviewed_tm"),
    ("scripts/apply_knowledge_review.py", "apply_knowledge_review"),
    (
        "scripts/publish_metadata_translation.py",
        "publish_metadata_translation_artifact",
    ),
)


class ContentSafetyReviewRequired(PermissionError):
    """Raised without retaining request or artifact content."""

    def __init__(self, payload_sha256: str, operation: str, reason_code: str):
        self.payload_sha256 = payload_sha256
        self.operation = operation
        self.reason_code = reason_code
        super().__init__(
            f"{operation} blocked with status=review_required "
            f"(reason={reason_code}, payload_sha256={payload_sha256})."
        )


def _payload_bytes(payload) -> bytes:
    if isinstance(payload, bytes):
        return payload
    if isinstance(payload, bytearray):
        return bytes(payload)
    if isinstance(payload, str):
        return payload.encode("utf-8")
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _payload_sha256(payload) -> str:
    return hashlib.sha256(_payload_bytes(payload)).hexdigest()


def _test_content_enabled() -> bool:
    if not bool(getattr(builtins, "_TRANSLATORAI_SYNTHETIC_TEST_MODE", False)):
        return False
    # Explicit environment values may restrict, but never create, runner authorization.
    if _TEST_CONTENT_ENV in os.environ:
        return os.environ[_TEST_CONTENT_ENV] == "1"
    return True


def _test_loopback_enabled() -> bool:
    if not bool(getattr(builtins, "_TRANSLATORAI_SYNTHETIC_TEST_MODE", False)):
        return False
    # Explicit environment values may restrict, but never create, runner authorization.
    if _TEST_LOOPBACK_ENV in os.environ:
        return os.environ[_TEST_LOOPBACK_ENV] == "1"
    return True


def _is_literal_loopback_endpoint(endpoint: str) -> bool:
    try:
        hostname = urlsplit(endpoint).hostname
    except (TypeError, ValueError):
        return False
    if not hostname:
        return False
    if hostname.casefold().rstrip(".") == "localhost":
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


def require_outbound_content_safety(
    payload,
    *,
    operation: str,
) -> str:
    """Refuse content requests until an authorized API content permit is available."""
    if not isinstance(operation, str) or not _OPERATION.fullmatch(operation):
        raise ValueError("Content safety operation identifier is invalid.")
    payload_sha256 = _payload_sha256(payload)
    if _test_content_enabled():
        return payload_sha256
    raise ContentSafetyReviewRequired(
        payload_sha256,
        operation,
        "api_content_safety_permit_unavailable",
    )


def require_outbound_network_safety(
    body,
    *,
    endpoint: str,
    operation: str,
) -> str:
    """Consume one request-bound API permit or allow synthetic loopback traffic."""
    if not isinstance(operation, str) or not _OPERATION.fullmatch(operation):
        raise ValueError("Content safety operation identifier is invalid.")
    payload_sha256 = _payload_sha256(body)
    if (
        _test_loopback_enabled()
        and isinstance(endpoint, str)
        and _is_literal_loopback_endpoint(endpoint)
    ):
        return payload_sha256
    from api_outbound_permit import (
        OutboundPermitError,
        consume_context_bound_api_outbound_permit,
    )

    try:
        permit_digest = consume_context_bound_api_outbound_permit(
            body,
            endpoint=endpoint,
            operation=operation,
        )
    except OutboundPermitError as exc:
        raise ContentSafetyReviewRequired(
            payload_sha256,
            operation,
            exc.reason_code,
        ) from None
    if permit_digest is not None:
        return permit_digest
    raise ContentSafetyReviewRequired(
        payload_sha256,
        operation,
        "api_content_safety_permit_unavailable",
    )


def require_content_safety_for_publication(
    payload,
    *,
    operation: str,
) -> str:
    """Refuse release artifacts until their current content has a qualified receipt."""
    if not isinstance(operation, str) or not _OPERATION.fullmatch(operation):
        raise ValueError("Content safety operation identifier is invalid.")
    payload_sha256 = _payload_sha256(payload)
    if _test_content_enabled():
        return payload_sha256
    raise ContentSafetyReviewRequired(
        payload_sha256,
        operation,
        "api_content_safety_permit_unavailable",
    )


def require_qualified_api_l2(
    payload,
    *,
    operation: str,
) -> str:
    """Prevent AI L2 pass receipts until the API reviewer is qualified."""
    if not isinstance(operation, str) or not _OPERATION.fullmatch(operation):
        raise ValueError("Content safety operation identifier is invalid.")
    payload_sha256 = _payload_sha256(payload)
    if _test_content_enabled():
        return payload_sha256
    raise ContentSafetyReviewRequired(
        payload_sha256,
        operation,
        "qualified_api_l2_reviewer_unavailable",
    )


def check_httpx2_sync_request(request) -> None:
    body = request.read()
    require_outbound_network_safety(
        body,
        endpoint=str(request.url),
        operation="provider_http_request",
    )


async def check_httpx2_async_request(request) -> None:
    body = await request.aread()
    require_outbound_network_safety(
        body,
        endpoint=str(request.url),
        operation="provider_http_request",
    )


def guarded_httpx2_sync_client(*, timeout):
    import httpx2

    return httpx2.Client(
        timeout=timeout,
        trust_env=True,
        event_hooks={"request": [check_httpx2_sync_request]},
    )


def guarded_httpx2_async_event_hooks() -> dict[str, list]:
    return {"request": [check_httpx2_async_request]}
