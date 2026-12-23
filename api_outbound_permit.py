"""Single-use in-process API permits backed by durable pre-send intents."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import threading
from urllib.parse import urlsplit

from api_route_qualification import (
    RouteQualificationReceiptError,
    load_route_qualification_receipt,
)


_CATEGORIES = frozenset(
    {"source_text", "translation_text", "book_knowledge"}
)
_HEX_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_ACTIVE_PERMIT: ContextVar[
    tuple[OneTimeApiOutboundPermit, OutboundPermitBinding] | None
] = ContextVar("translatorai_api_outbound_permit", default=None)
_ACTIVE_LOGICAL_CALL_INTENT_ID: ContextVar[str | None] = ContextVar(
    "translatorai_logical_api_call_intent_id",
    default=None,
)


class OutboundPermitError(PermissionError):
    """A permit or its durable intent cannot authorize this request."""

    reason_code = "api_outbound_permit_invalid"


class OutboundPermitReplayError(OutboundPermitError):
    """A durable intent already exists and cannot be issued again."""

    reason_code = "api_outbound_intent_replay"


class OutboundPermitBindingError(OutboundPermitError):
    """The active permit does not match the actual request."""

    reason_code = "api_outbound_permit_binding_mismatch"


class OutboundPermitStorageError(OutboundPermitError):
    """The durable intent could not be recorded safely."""

    reason_code = "api_outbound_intent_unavailable"


class OutboundPermitPrerequisiteError(OutboundPermitError):
    """Verified workflow or route qualification evidence is missing or stale."""

    reason_code = "api_outbound_prerequisite_unavailable"


def _canonical_bytes(value: dict) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def logical_api_call_intent_id(
    *,
    run_id: str,
    scope_type: str,
    scope_id: str,
    stage: str,
    attempt: int,
) -> str:
    """Build a deterministic intent ID for one logical call across restarts."""
    if not isinstance(run_id, str) or not _IDENTIFIER.fullmatch(run_id):
        raise ValueError("run_id is invalid.")
    if (
        not isinstance(scope_type, str)
        or scope_type not in {"episode", "evaluation_case"}
    ):
        raise ValueError("scope_type is invalid.")
    if (
        not isinstance(scope_id, str)
        or not scope_id
        or len(scope_id) > 512
        or "\0" in scope_id
    ):
        raise ValueError("scope_id is invalid.")
    if not isinstance(stage, str) or not _IDENTIFIER.fullmatch(stage):
        raise ValueError("stage is invalid.")
    if isinstance(attempt, bool) or not isinstance(attempt, int) or attempt < 1:
        raise ValueError("attempt must be a positive integer.")
    identity = {
        "attempt": attempt,
        "run_id": run_id,
        "schema": 1,
        "scope_id": scope_id,
        "scope_type": scope_type,
        "stage": stage,
    }
    return f"logical-call:{_sha256(_canonical_bytes(identity))}"


def _is_link(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (callable(is_junction) and is_junction())


@dataclass(frozen=True)
class OutboundPermitBinding:
    intent_id: str
    run_id: str
    bundle_sha256: str
    approval_sha256: str
    policy_sha256: str
    profile_sha256: str
    provider_id: str
    endpoint: str
    protocol: str
    model: str
    grant_categories: tuple[str, ...]
    operation: str
    payload_sha256: str
    expires_at: datetime

    def __post_init__(self) -> None:
        for field_name in ("intent_id", "run_id", "operation"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
                raise ValueError(f"{field_name} is invalid.")
        for field_name in ("provider_id", "protocol", "model"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value or len(value) > 256:
                raise ValueError(f"{field_name} is invalid.")
        for field_name in (
            "bundle_sha256",
            "approval_sha256",
            "policy_sha256",
            "profile_sha256",
            "payload_sha256",
        ):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not _HEX_SHA256.fullmatch(value):
                raise ValueError(f"{field_name} is invalid.")
        if not isinstance(self.endpoint, str):
            raise ValueError("endpoint is invalid.")
        try:
            parsed = urlsplit(self.endpoint)
            valid_endpoint = (
                parsed.scheme in {"http", "https"}
                and bool(parsed.hostname)
                and parsed.username is None
                and parsed.password is None
                and not parsed.fragment
            )
        except ValueError:
            valid_endpoint = False
        if not valid_endpoint:
            raise ValueError("endpoint is invalid.")
        if (
            not isinstance(self.grant_categories, tuple)
            or not self.grant_categories
            or len(set(self.grant_categories)) != len(self.grant_categories)
            or not set(self.grant_categories) <= _CATEGORIES
        ):
            raise ValueError("grant_categories are invalid.")
        if not isinstance(self.expires_at, datetime):
            raise ValueError("expires_at is invalid.")
        if self.expires_at.tzinfo is None or self.expires_at.utcoffset() is None:
            raise ValueError("expires_at must include a timezone.")
        object.__setattr__(
            self,
            "expires_at",
            self.expires_at.astimezone(timezone.utc),
        )

    def canonical_record(self) -> dict:
        return {
            "approval_sha256": self.approval_sha256,
            "bundle_sha256": self.bundle_sha256,
            "endpoint": self.endpoint,
            "expires_at_utc": self.expires_at.isoformat(),
            "grant_categories": list(self.grant_categories),
            "intent_id": self.intent_id,
            "model": self.model,
            "operation": self.operation,
            "payload_sha256": self.payload_sha256,
            "policy_sha256": self.policy_sha256,
            "profile_sha256": self.profile_sha256,
            "protocol": self.protocol,
            "provider_id": self.provider_id,
            "run_id": self.run_id,
            "schema": 1,
        }

    @property
    def binding_sha256(self) -> str:
        return _sha256(_canonical_bytes(self.canonical_record()))


@dataclass(frozen=True)
class OutboundPermitPrerequisites:
    """Binding values obtained after the workflow's existing validations."""

    verified_run_id: str | None = None
    verified_bundle_sha256: str | None = None
    verified_approval_sha256: str | None = None
    verified_policy_sha256: str | None = None
    active_profile_sha256: str | None = None
    active_grant_categories: tuple[str, ...] | None = None
    route_qualification_receipt_path: str | os.PathLike[str] | None = None


class OutboundIntentLedger:
    """Create-only intent storage; any existing marker blocks automatic replay."""

    def __init__(self, root: str | os.PathLike[str]):
        path = Path(root).expanduser()
        if not path.is_absolute():
            raise ValueError("Intent ledger root must be absolute.")
        self.root = path

    def record_before_send(
        self,
        binding: OutboundPermitBinding,
        *,
        now: datetime,
    ) -> Path:
        try:
            if any(_is_link(parent) for parent in (self.root, *self.root.parents)):
                raise OutboundPermitStorageError(
                    "Intent ledger path cannot contain a link."
                )
            self.root.mkdir(parents=True, exist_ok=True)
            if not self.root.is_dir():
                raise OutboundPermitStorageError(
                    "Intent ledger root is not a directory."
                )
        except OutboundPermitError:
            raise
        except OSError:
            raise OutboundPermitStorageError(
                "Intent ledger directory is unavailable."
            ) from None

        intent_key = _sha256(binding.intent_id.encode("utf-8"))
        path = self.root / f"{intent_key}.json"
        endpoint_key = _sha256(binding.endpoint.encode("utf-8"))
        provider_key = _sha256(
            "\0".join((binding.provider_id, binding.protocol, binding.model)).encode(
                "utf-8"
            )
        )
        record = {
            "binding_sha256": binding.binding_sha256,
            "created_at_utc": now.astimezone(timezone.utc).isoformat(),
            "endpoint_sha256": endpoint_key,
            "expires_at_utc": binding.expires_at.isoformat(),
            "intent_id_sha256": intent_key,
            "operation": binding.operation,
            "payload_sha256": binding.payload_sha256,
            "provider_route_sha256": provider_key,
            "schema": 1,
            "status": "sent_unknown",
        }
        encoded = _canonical_bytes(record)
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(path, flags, 0o600)
        except FileExistsError:
            raise OutboundPermitReplayError(
                "This outbound intent already exists; automatic replay is denied."
            ) from None
        except OSError:
            raise OutboundPermitStorageError(
                "Outbound intent could not be created."
            ) from None

        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
        except OSError:
            # Keep a partial marker: its presence must continue to block replay.
            raise OutboundPermitStorageError(
                "Outbound intent could not be flushed safely."
            ) from None
        return path


class OneTimeApiOutboundPermit:
    """A request-bound permit that exists only in this process."""

    def __init__(self, binding: OutboundPermitBinding):
        self.binding = binding
        self._consumed = False
        self._lock = threading.Lock()

    def consume(
        self,
        body,
        *,
        endpoint: str,
        operation: str,
        current_binding: OutboundPermitBinding,
        now: datetime,
    ) -> str:
        with self._lock:
            if self._consumed:
                raise OutboundPermitReplayError(
                    "This in-memory permit has already been consumed."
                )
            self._consumed = True

        if now.tzinfo is None or now.utcoffset() is None:
            raise OutboundPermitBindingError("Request time must include a timezone.")
        if now.astimezone(timezone.utc) >= self.binding.expires_at:
            raise OutboundPermitBindingError("This in-memory permit has expired.")
        if current_binding != self.binding:
            raise OutboundPermitBindingError(
                "Current run, route, grants, or policy differ from the permit."
            )
        if endpoint != self.binding.endpoint or operation != self.binding.operation:
            raise OutboundPermitBindingError(
                "Request endpoint or operation differs from the permit."
            )
        if _sha256(_payload_bytes(body)) != self.binding.payload_sha256:
            raise OutboundPermitBindingError(
                "Serialized request body differs from the permit."
            )
        return self.binding.payload_sha256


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


def issue_api_outbound_permit(
    binding: OutboundPermitBinding,
    *,
    intent_ledger: OutboundIntentLedger | str | os.PathLike[str],
    now: datetime | None = None,
) -> OneTimeApiOutboundPermit:
    if not isinstance(binding, OutboundPermitBinding):
        raise TypeError("binding must be an OutboundPermitBinding.")
    issued_at = now or datetime.now(timezone.utc)
    if issued_at.tzinfo is None or issued_at.utcoffset() is None:
        raise ValueError("now must include a timezone.")
    issued_at = issued_at.astimezone(timezone.utc)
    if issued_at >= binding.expires_at:
        raise OutboundPermitBindingError("Cannot issue an expired permit.")
    ledger = (
        intent_ledger
        if isinstance(intent_ledger, OutboundIntentLedger)
        else OutboundIntentLedger(intent_ledger)
    )
    ledger.record_before_send(binding, now=issued_at)
    return OneTimeApiOutboundPermit(binding)


def issue_production_api_outbound_permit(
    binding: OutboundPermitBinding,
    *,
    prerequisites: OutboundPermitPrerequisites,
    intent_ledger: OutboundIntentLedger | str | os.PathLike[str],
    now: datetime | None = None,
) -> OneTimeApiOutboundPermit:
    """Issue only after validated run, approval, grants, and route evidence match.

    The prerequisite values must come from the workflow's current validators.
    This function does not authenticate their origin, and no production workflow
    currently calls it.
    """
    if not isinstance(binding, OutboundPermitBinding):
        raise TypeError("binding must be an OutboundPermitBinding.")
    if not isinstance(prerequisites, OutboundPermitPrerequisites):
        raise OutboundPermitPrerequisiteError(
            "Verified API outbound prerequisites are unavailable."
        )

    expected_values = (
        ("verified_run_id", binding.run_id),
        ("verified_bundle_sha256", binding.bundle_sha256),
        ("verified_approval_sha256", binding.approval_sha256),
        ("verified_policy_sha256", binding.policy_sha256),
        ("active_profile_sha256", binding.profile_sha256),
    )
    if any(
        getattr(prerequisites, field_name) != expected
        for field_name, expected in expected_values
    ):
        raise OutboundPermitPrerequisiteError(
            "Verified API outbound prerequisites do not match the request."
        )
    active_categories = prerequisites.active_grant_categories
    if (
        not isinstance(active_categories, tuple)
        or any(not isinstance(category, str) for category in active_categories)
        or len(set(active_categories)) != len(active_categories)
        or set(active_categories) != set(binding.grant_categories)
    ):
        raise OutboundPermitPrerequisiteError(
            "Verified API outbound prerequisites do not match the request."
        )
    receipt_path = prerequisites.route_qualification_receipt_path
    if not isinstance(receipt_path, (str, os.PathLike)) or not str(receipt_path):
        raise OutboundPermitPrerequisiteError(
            "Route qualification receipt is unavailable."
        )

    expected_route = {
        "provider_id": binding.provider_id,
        "endpoint": binding.endpoint,
        "protocol": binding.protocol,
        "model": binding.model,
        "profile_sha256": binding.profile_sha256,
        "grant_categories": tuple(sorted(binding.grant_categories)),
    }
    try:
        load_route_qualification_receipt(
            receipt_path,
            expected_route=expected_route,
            expected_policy_sha256=binding.policy_sha256,
            now=now,
        )
    except RouteQualificationReceiptError:
        raise OutboundPermitPrerequisiteError(
            "Route qualification receipt is unavailable or does not match."
        ) from None

    return issue_api_outbound_permit(
        binding,
        intent_ledger=intent_ledger,
        now=now,
    )


@contextmanager
def bind_api_outbound_permit(
    permit: OneTimeApiOutboundPermit,
    current_binding: OutboundPermitBinding,
):
    if not isinstance(permit, OneTimeApiOutboundPermit):
        raise TypeError("permit must be a OneTimeApiOutboundPermit.")
    if not isinstance(current_binding, OutboundPermitBinding):
        raise TypeError("current_binding must be an OutboundPermitBinding.")
    token = _ACTIVE_PERMIT.set((permit, current_binding))
    try:
        yield
    finally:
        _ACTIVE_PERMIT.reset(token)


@contextmanager
def bind_logical_api_call_intent(intent_id: str):
    if not isinstance(intent_id, str) or not _IDENTIFIER.fullmatch(intent_id):
        raise ValueError("Logical API call intent ID is invalid.")
    token = _ACTIVE_LOGICAL_CALL_INTENT_ID.set(intent_id)
    try:
        yield
    finally:
        _ACTIVE_LOGICAL_CALL_INTENT_ID.reset(token)


def active_logical_api_call_intent_id() -> str | None:
    return _ACTIVE_LOGICAL_CALL_INTENT_ID.get()


def consume_context_bound_api_outbound_permit(
    body,
    *,
    endpoint: str,
    operation: str,
    now: datetime | None = None,
) -> str | None:
    active = _ACTIVE_PERMIT.get()
    if active is None:
        return None
    permit, current_binding = active
    if _ACTIVE_LOGICAL_CALL_INTENT_ID.get() != permit.binding.intent_id:
        raise OutboundPermitBindingError(
            "Logical call identity does not match the active permit."
        )
    return permit.consume(
        body,
        endpoint=endpoint,
        operation=operation,
        current_binding=current_binding,
        now=now or datetime.now(timezone.utc),
    )
