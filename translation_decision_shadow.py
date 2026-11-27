"""Hash-bound, advisory-only Gemini Decision audits for translation candidates."""

import hashlib
import json
import math
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from ai_translation_review import _load_review_context
from gemini_decision import (
    TRANSLATION_RISK_POLICY_ID,
    audit_translation_candidate_risk,
    translation_risk_input_char_count,
)
from translation_review_state import _lock_episode_workflow
from utils import (
    open_regular_file,
    write_new_child_bytes_atomically,
    write_text_atomically,
)


_SHADOW_DIRECTORY = "DecisionShadow"
_SCHEMA_VERSION = 1
_MAX_REVIEW_TEXT_CHARS = 64_000
_MAX_RECORD_BYTES = 64 * 1024
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_RESULT_FIELDS = {
    "request_sha256",
    "policy_id",
    "input_sha256",
    "request_count",
    "status",
    "risk_checks",
    "latency_ms",
    "provider_input_tokens",
}
_RECORD_FIELDS = {
    "schema_version",
    "status",
    "run_id",
    "work_id",
    "episode_id",
    "source_version_id",
    "source_sha256",
    "candidate_revision",
    "candidate_relative_path",
    "candidate_sha256",
    "policy_sha256",
    "request_sha256",
    "input_sha256",
    "policy_id",
    "model",
    "google_data_tier",
    "attempt",
    "source_chars",
    "translation_chars",
    "serialized_input_chars",
    "created_at",
    "updated_at",
    "advisory_only",
    "publication_effect",
    "result",
    "resolution",
}
_TERMINAL_STATUSES = {
    "completed",
    "invalid_response",
    "prompt_blocked",
    "request_error",
}
_RESULT_STATUSES = _TERMINAL_STATUSES
_RISK_CHECKS = {
    "semantic_distortion",
    "material_omission",
    "unsupported_addition",
}


class TranslationDecisionShadowError(RuntimeError):
    """Raised when a shadow audit cannot safely proceed or resume."""


def _canonical_json(value):
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


def _now_utc():
    return datetime.now(timezone.utc).isoformat()


def _is_reparse_point(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (callable(is_junction) and is_junction())


def _review_context(
    run_directory,
    episode_id,
    *,
    candidate_file,
    review_policy_file,
):
    return _load_review_context(
        run_directory,
        episode_id,
        candidate_file=candidate_file,
        review_policy_file=review_policy_file,
        max_review_text_chars=_MAX_REVIEW_TEXT_CHARS,
        max_rework_attempts=None,
    )


def _context_identity(context):
    return {
        "run_id": context["run"]["run_id"],
        "work_id": context["run"]["work_id"],
        "episode_id": context["episode"]["episode_id"],
        "source_version_id": context["episode"]["source_version_id"],
        "source_sha256": context["source_sha256"],
        "candidate_revision": context["candidate_revision"],
        "candidate_relative_path": context["candidate_relative_path"],
        "candidate_sha256": context["candidate_sha256"],
        "policy_sha256": context["policy_sha256"],
    }


def _shadow_root(context, *, create):
    run_root = context["run_root"]
    review_root = run_root / "AIReviews"
    if _is_reparse_point(review_root):
        raise TranslationDecisionShadowError(
            "AI review directory must not be a link or junction."
        )
    if create:
        review_root.mkdir(exist_ok=True)
    if review_root.exists() and not review_root.is_dir():
        raise TranslationDecisionShadowError(
            "AI review directory is invalid."
        )

    episode_id = context["episode"]["episode_id"]
    episode_root = review_root / episode_id
    if _is_reparse_point(episode_root):
        raise TranslationDecisionShadowError(
            "AI episode review directory must not be a link or junction."
        )
    if create and review_root.is_dir():
        episode_root.mkdir(exist_ok=True)
    if episode_root.exists() and not episode_root.is_dir():
        raise TranslationDecisionShadowError(
            "AI episode review directory is invalid."
        )

    shadow_root = episode_root / _SHADOW_DIRECTORY
    if _is_reparse_point(shadow_root):
        raise TranslationDecisionShadowError(
            "Decision shadow directory must not be a link or junction."
        )
    if create and episode_root.is_dir():
        shadow_root.mkdir(exist_ok=True)
    if shadow_root.exists() and not shadow_root.is_dir():
        raise TranslationDecisionShadowError(
            "Decision shadow directory is invalid."
        )
    return shadow_root


def _validate_result(result, request_sha256, input_sha256):
    if (
        not isinstance(result, dict)
        or set(result) != _RESULT_FIELDS
        or result.get("request_sha256") != request_sha256
        or result.get("input_sha256") != input_sha256
        or result.get("policy_id") != TRANSLATION_RISK_POLICY_ID
        or isinstance(result.get("request_count"), bool)
        or result.get("request_count") != 1
        or result.get("status") not in _RESULT_STATUSES
    ):
        raise TranslationDecisionShadowError(
            "Decision shadow result fields are invalid."
        )
    latency = result["latency_ms"]
    if latency is not None and (
        isinstance(latency, bool)
        or not isinstance(latency, (int, float))
        or not math.isfinite(latency)
        or latency < 0
    ):
        raise TranslationDecisionShadowError(
            "Decision shadow latency is invalid."
        )
    tokens = result["provider_input_tokens"]
    if tokens is not None and (
        isinstance(tokens, bool)
        or not isinstance(tokens, int)
        or tokens < 0
    ):
        raise TranslationDecisionShadowError(
            "Decision shadow token usage is invalid."
        )
    checks = result["risk_checks"]
    if result["status"] == "completed":
        if not isinstance(checks, dict) or set(checks) != _RISK_CHECKS:
            raise TranslationDecisionShadowError(
                "Decision shadow checks are invalid."
            )
        for check in checks.values():
            if (
                not isinstance(check, dict)
                or set(check) != {"yes_probability", "confidence"}
                or isinstance(check["yes_probability"], bool)
                or not isinstance(check["yes_probability"], (int, float))
                or not math.isfinite(check["yes_probability"])
                or not 0.01 <= check["yes_probability"] <= 0.99
                or any(
                    isinstance(check[field], bool)
                    or not isinstance(check[field], (int, float))
                    or not math.isfinite(check[field])
                    or not 0 <= check[field] <= 1
                    for field in ("confidence",)
                )
            ):
                raise TranslationDecisionShadowError(
                    "Decision shadow numeric signal is invalid."
                )
    elif checks is not None:
        raise TranslationDecisionShadowError(
            "Failed Decision shadow result must not contain signals."
        )
    return result


def _validate_record(record, identity):
    if (
        not isinstance(record, dict)
        or set(record) != _RECORD_FIELDS
        or record.get("schema_version") != _SCHEMA_VERSION
        or any(record.get(key) != value for key, value in identity.items())
        or record.get("policy_id") != TRANSLATION_RISK_POLICY_ID
        or record.get("model") != "gemini-decision-1"
        or record.get("status")
        not in _RESULT_STATUSES | {"sent_unknown", "resolved_not_sent"}
        or record.get("advisory_only") is not True
        or record.get("publication_effect") != "none"
        or isinstance(record.get("attempt"), bool)
        or not isinstance(record.get("attempt"), int)
        or record["attempt"] <= 0
        or not all(
            isinstance(record.get(field), str)
            and _SHA256.fullmatch(record[field])
            for field in ("request_sha256", "input_sha256")
        )
        or record.get("google_data_tier") not in {"paid", "free_approved"}
        or not isinstance(record.get("created_at"), str)
        or not isinstance(record.get("updated_at"), str)
        or any(
            isinstance(record.get(field), bool)
            or not isinstance(record.get(field), int)
            or record[field] <= 0
            for field in (
                "source_chars",
                "translation_chars",
                "serialized_input_chars",
            )
        )
    ):
        raise TranslationDecisionShadowError(
            "Decision shadow record identity or fields are invalid."
        )
    if record["status"] in _RESULT_STATUSES:
        _validate_result(
            record["result"],
            record["request_sha256"],
            record["input_sha256"],
        )
        if record["resolution"] is not None:
            raise TranslationDecisionShadowError(
                "Completed Decision shadow record has a resolution."
            )
    elif record["status"] == "sent_unknown":
        if record["result"] is not None or record["resolution"] is not None:
            raise TranslationDecisionShadowError(
                "Unknown Decision shadow record contains an outcome."
            )
    elif (
        record["result"] is not None
        or not isinstance(record["resolution"], dict)
        or set(record["resolution"]) != {"action", "resolved_at"}
        or record["resolution"]["action"] != "confirmed_not_sent"
        or not isinstance(record["resolution"]["resolved_at"], str)
    ):
        raise TranslationDecisionShadowError(
            "Decision shadow resolution record is invalid."
        )
    return record


class _ShadowLedger:
    def __init__(self, context, serialized_input_chars, *, resolve_unknown):
        self.context = context
        self.identity = _context_identity(context)
        self.serialized_input_chars = serialized_input_chars
        self.resolve_unknown = resolve_unknown
        identity_bytes = _canonical_json(
            {
                **self.identity,
                "policy_id": TRANSLATION_RISK_POLICY_ID,
            }
        )
        self.identity_sha256 = hashlib.sha256(identity_bytes).hexdigest()
        self.root = _shadow_root(context, create=False)
        self.pending_path = None

    def _attempt_path(self, number):
        return self.root / (
            f"risk-{self.identity_sha256}-attempt-{number:04d}.json"
        )

    def _read_record(self, path):
        if _is_reparse_point(path):
            raise TranslationDecisionShadowError(
                "Decision shadow record must not be a link or junction."
            )
        try:
            with open_regular_file(path, binary=True) as stream:
                raw = stream.read(_MAX_RECORD_BYTES + 1)
            if len(raw) > _MAX_RECORD_BYTES:
                raise ValueError("record too large")
            record = json.loads(
                raw.decode("utf-8"),
                object_pairs_hook=self._reject_duplicate_keys,
            )
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            raise TranslationDecisionShadowError(
                "Decision shadow record could not be read safely."
            ) from exc
        return _validate_record(record, self.identity)

    @staticmethod
    def _reject_duplicate_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON field")
            result[key] = value
        return result

    def _records(self):
        if not self.root.exists():
            return []
        prefix = f"risk-{self.identity_sha256}-attempt-"
        paths = sorted(
            path
            for path in self.root.iterdir()
            if path.name.startswith(prefix) and path.suffix == ".json"
        )
        records = []
        for expected_number, path in enumerate(paths, start=1):
            match = re.fullmatch(
                rf"{re.escape(prefix)}([0-9]{{4}})\.json",
                path.name,
            )
            if match is None or int(match.group(1)) != expected_number:
                raise TranslationDecisionShadowError(
                    "Decision shadow attempt sequence is incomplete."
                )
            record = self._read_record(path)
            if record["attempt"] != expected_number:
                raise TranslationDecisionShadowError(
                    "Decision shadow attempt number does not match its file."
                )
            records.append((path, record))
        return records

    def latest(self):
        records = self._records()
        return records[-1] if records else None

    def preview_state(self):
        latest = self.latest()
        if latest is None:
            return None
        return {
            "status": latest[1]["status"],
            "attempt": latest[1]["attempt"],
            "report_path": str(latest[0]),
        }

    def _new_record(self, event, attempt):
        source_text = self.context["source_bytes"].decode("utf-8")
        translation_text = self.context["candidate_bytes"].decode("utf-8")
        return {
            "schema_version": _SCHEMA_VERSION,
            "status": "sent_unknown",
            **self.identity,
            "request_sha256": event["request_sha256"],
            "input_sha256": event["input_sha256"],
            "policy_id": TRANSLATION_RISK_POLICY_ID,
            "model": "gemini-decision-1",
            "google_data_tier": event.get("google_data_tier", "unknown"),
            "attempt": attempt,
            "source_chars": len(source_text),
            "translation_chars": len(translation_text),
            "serialized_input_chars": self.serialized_input_chars,
            "created_at": _now_utc(),
            "updated_at": _now_utc(),
            "advisory_only": True,
            "publication_effect": "none",
            "result": None,
            "resolution": None,
        }

    def _write_new(self, path, record):
        self.root = _shadow_root(self.context, create=True)
        _validate_record(record, self.identity)
        payload = _canonical_json(record)
        if len(payload) > _MAX_RECORD_BYTES:
            raise TranslationDecisionShadowError(
                "Decision shadow record exceeds its size limit."
            )
        try:
            write_new_child_bytes_atomically(str(self.root), path.name, payload)
        except FileExistsError as exc:
            raise TranslationDecisionShadowError(
                "A concurrent Decision shadow attempt already exists."
            ) from exc

    def _replace(self, path, record):
        _validate_record(record, self.identity)
        payload = _canonical_json(record)
        if len(payload) > _MAX_RECORD_BYTES:
            raise TranslationDecisionShadowError(
                "Decision shadow record exceeds its size limit."
            )
        write_text_atomically(str(path), payload.decode("utf-8"))

    def __call__(self, action, event):
        if action == "lookup":
            if set(event) != {
                "request_sha256",
                "policy_id",
                "google_data_tier",
                "input_sha256",
            }:
                raise TranslationDecisionShadowError(
                    "Decision shadow request identity is invalid."
                )
            if (
                event["policy_id"] != TRANSLATION_RISK_POLICY_ID
                or event["google_data_tier"] not in {"paid", "free_approved"}
                or not _SHA256.fullmatch(event["request_sha256"])
                or not _SHA256.fullmatch(event["input_sha256"])
            ):
                raise TranslationDecisionShadowError(
                    "Decision shadow request identity is invalid."
                )
            latest = self.latest()
            if latest is None:
                return None
            path, record = latest
            if (
                record["request_sha256"] != event["request_sha256"]
                or record["input_sha256"] != event["input_sha256"]
            ):
                raise TranslationDecisionShadowError(
                    "A prior Decision shadow attempt used a different request identity."
                )
            if record["status"] in _TERMINAL_STATUSES:
                return record["result"]
            if record["status"] == "sent_unknown":
                if not self.resolve_unknown:
                    raise TranslationDecisionShadowError(
                        "A prior request is sent_unknown; check Google request "
                        "records and explicitly resolve it before any retry."
                    )
                record["status"] = "resolved_not_sent"
                record["resolution"] = {
                    "action": "confirmed_not_sent",
                    "resolved_at": _now_utc(),
                }
                record["updated_at"] = _now_utc()
                self._replace(path, record)
            return None

        if action == "prepare":
            if set(event) != {
                "request_sha256",
                "policy_id",
                "google_data_tier",
                "input_sha256",
            }:
                raise TranslationDecisionShadowError(
                    "Decision shadow request identity is invalid."
                )
            if (
                event["policy_id"] != TRANSLATION_RISK_POLICY_ID
                or event["google_data_tier"] not in {"paid", "free_approved"}
                or not _SHA256.fullmatch(event["request_sha256"])
                or not _SHA256.fullmatch(event["input_sha256"])
            ):
                raise TranslationDecisionShadowError(
                    "Decision shadow request identity is invalid."
                )
            if self.pending_path is not None:
                raise TranslationDecisionShadowError(
                    "Decision shadow already has a pending attempt."
                )
            latest = self.latest()
            if latest is not None:
                previous_path, previous = latest
                if (
                    previous["request_sha256"] != event["request_sha256"]
                    or previous["input_sha256"] != event["input_sha256"]
                ):
                    raise TranslationDecisionShadowError(
                        "A prior Decision shadow attempt used a different request identity."
                    )
                if previous["status"] != "resolved_not_sent":
                    raise TranslationDecisionShadowError(
                        "Decision shadow attempt is not eligible for a new request."
                    )
                attempt = previous["attempt"] + 1
            else:
                attempt = 1
            path = self._attempt_path(attempt)
            record = self._new_record(event, attempt)
            self._write_new(path, record)
            self.pending_path = path
            return None

        if action == "complete":
            if self.pending_path is None:
                raise TranslationDecisionShadowError(
                    "Decision shadow completion has no prepared intent."
                )
            record = self._read_record(self.pending_path)
            if record["status"] != "sent_unknown":
                raise TranslationDecisionShadowError(
                    "Decision shadow intent is no longer pending."
                )
            if not isinstance(event, dict) or set(event) != (
                _RESULT_FIELDS | {"google_data_tier"}
            ):
                raise TranslationDecisionShadowError(
                    "Decision shadow completion fields are invalid."
                )
            if event["google_data_tier"] != record["google_data_tier"]:
                raise TranslationDecisionShadowError(
                    "Decision shadow completion data tier does not match its intent."
                )
            result = {key: event[key] for key in _RESULT_FIELDS}
            _validate_result(
                result,
                record["request_sha256"],
                record["input_sha256"],
            )
            record["status"] = result["status"]
            record["result"] = result
            record["updated_at"] = _now_utc()
            self._replace(self.pending_path, record)
            return None

        raise TranslationDecisionShadowError(
            "Decision shadow callback action is invalid."
        )


def _preview(context, input_chars, previous):
    return {
        "action": "preview",
        "receiver": "Google Gemini Decisions API / gemini-decision-1",
        "source_sha256": context["source_sha256"],
        "candidate_sha256": context["candidate_sha256"],
        "candidate_revision": context["candidate_revision"],
        "review_policy_sha256": context["policy_sha256"],
        "source_chars": len(context["source_bytes"].decode("utf-8")),
        "translation_chars": len(context["candidate_bytes"].decode("utf-8")),
        "serialized_input_chars": input_chars,
        "max_serialized_input_chars": 24_000,
        "policy_id": TRANSLATION_RISK_POLICY_ID,
        "advisory_only": True,
        "publication_effect": "none",
        "previous_attempt": previous,
    }


async def run_translation_decision_shadow(
    run_directory,
    episode_id,
    review_policy_file,
    *,
    candidate_file=None,
    send=False,
    resolve_unknown_not_sent=False,
    input_fn=input,
    output_fn=print,
    profile_activator=None,
    audit_function=None,
):
    """Preview or explicitly send one hash-bound Decision risk audit."""
    if not isinstance(send, bool) or not isinstance(
        resolve_unknown_not_sent, bool
    ):
        raise ValueError("Decision shadow action flags must be boolean.")
    context = _review_context(
        run_directory,
        episode_id,
        candidate_file=candidate_file,
        review_policy_file=review_policy_file,
    )
    source_text = context["source_bytes"].decode("utf-8")
    translation_text = context["candidate_bytes"].decode("utf-8")
    input_chars = translation_risk_input_char_count(
        source_text,
        translation_text,
    )
    ledger = _ShadowLedger(
        context,
        input_chars,
        resolve_unknown=resolve_unknown_not_sent,
    )
    previous = ledger.preview_state()
    if resolve_unknown_not_sent and (
        previous is None or previous["status"] != "sent_unknown"
    ):
        raise TranslationDecisionShadowError(
            "There is no sent_unknown attempt to resolve."
        )
    if previous is not None:
        if previous["status"] in _TERMINAL_STATUSES:
            return {
                "action": "reused",
                "status": previous["status"],
                "result_path": previous["report_path"],
                "publication_effect": "none",
                "advisory_only": True,
            }
        if resolve_unknown_not_sent and previous["status"] != "sent_unknown":
            raise TranslationDecisionShadowError(
                "There is no sent_unknown attempt to resolve."
            )
    if not send:
        return _preview(context, input_chars, previous)

    if output_fn is not None:
        output_fn(
            json.dumps(
                _preview(context, input_chars, previous),
                ensure_ascii=True,
                sort_keys=True,
            )
        )
    if (
        previous is not None
        and previous["status"] == "sent_unknown"
        and not resolve_unknown_not_sent
    ):
        raise TranslationDecisionShadowError(
            "A prior request is sent_unknown; check Google request records "
            "and explicitly resolve it before any retry."
        )
    if input_fn("Send source and translation to Google Gemini Decision 1? Type SEND > ").strip() != "SEND":
        return {
            "action": "cancelled",
            "reason": "send_not_confirmed",
            "publication_effect": "none",
        }
    if previous is not None and previous["status"] == "sent_unknown":
        if (
            input_fn(
                "Only continue after Google request records confirm no request "
                "was received. Type CONFIRM NOT SENT > "
            ).strip()
            != "CONFIRM NOT SENT"
        ):
            return {
                "action": "cancelled",
                "reason": "unknown_request_not_resolved",
                "publication_effect": "none",
            }

    from api_pool_runtime import activate_saved_decision_environment
    from pipeline import Config

    async with _lock_episode_workflow(
        context["run_root"],
        context["episode"]["episode_id"],
    ):
        current = _review_context(
            run_directory,
            episode_id,
            candidate_file=candidate_file,
            review_policy_file=review_policy_file,
        )
        if _context_identity(current) != _context_identity(context):
            raise TranslationDecisionShadowError(
                "The source, candidate, or review policy changed after confirmation."
            )
        current_ledger = _ShadowLedger(
            current,
            input_chars,
            resolve_unknown=resolve_unknown_not_sent,
        )
        current_previous = current_ledger.preview_state()
        if current_previous is not None:
            if current_previous["status"] in _TERMINAL_STATUSES:
                return {
                    "action": "reused",
                    "status": current_previous["status"],
                    "result_path": current_previous["report_path"],
                    "publication_effect": "none",
                    "advisory_only": True,
                }
            if current_previous["status"] == "sent_unknown" and not (
                resolve_unknown_not_sent
            ):
                raise TranslationDecisionShadowError(
                    "A prior request is sent_unknown; check Google request "
                    "records and explicitly resolve it before any retry."
                )

        activate = profile_activator or activate_saved_decision_environment
        if not activate():
            raise TranslationDecisionShadowError(
                "No saved Gemini Decision binding is available."
            )
        from utils import parse_api_timeout, parse_provider_data_policy

        Config.API_TIMEOUT = parse_api_timeout(
            os.environ.get("API_TIMEOUT", Config.DEFAULT_API_TIMEOUT)
        )
        Config.PROVIDER_DATA_POLICY = parse_provider_data_policy(
            os.environ.get("PROVIDER_DATA_POLICY", "{}")
        )
        execute = audit_function or audit_translation_candidate_risk
        result = execute(
            source_text,
            translation_text,
            provider_data_policy=Config.PROVIDER_DATA_POLICY,
            api_timeout=Config.API_TIMEOUT,
            request_intent_callback=current_ledger,
        )
        final_attempt = current_ledger.latest()
        if final_attempt is None or final_attempt[1]["status"] not in _TERMINAL_STATUSES:
            raise TranslationDecisionShadowError(
                "Decision shadow result was not durably recorded."
            )
        return {
            "action": "audited",
            "status": result["status"],
            "result_path": str(final_attempt[0]),
            "result": result,
            "publication_effect": "none",
            "advisory_only": True,
        }
