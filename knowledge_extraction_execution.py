"""Recoverable local execution state for bounded knowledge extraction."""

import errno
import hashlib
import json
import math
import os
import re
import stat
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Awaitable, Callable

from utils import open_regular_file, resolve_child_path, write_new_child_bytes_atomically


_REQUEST_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_PROVIDER_RESPONSE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,255}\Z")
_SYNTHESIS_REQUEST_ID = re.compile(
    r"(synthesis-R[0-9]{3}B[0-9]{4})(?:-retry-([0-9]{4}))?\Z"
)
_SYNTHESIS_VERSION_FIELDS = (
    "synthesis_evidence_contract_version",
    "synthesis_prompt_version",
)
_SYNTHESIS_BATCH_POLICY_FIELDS = (
    "synthesis_batch_policy_version",
    "synthesis_max_candidates_per_batch",
)
_MAX_STATE_BYTES = 4 * 1024 * 1024
_MAX_RESPONSE_BYTES = 2 * 1024 * 1024


def _synthesis_request_metadata(phase: str, request_payload: dict) -> dict:
    allowed_fields = (
        *_SYNTHESIS_VERSION_FIELDS,
        *_SYNTHESIS_BATCH_POLICY_FIELDS,
    )
    metadata = {
        field: request_payload[field]
        for field in allowed_fields
        if field in request_payload
    }
    if not metadata:
        return {}
    version_fields_present = set(_SYNTHESIS_VERSION_FIELDS).issubset(metadata)
    batch_policy_fields_present = set(_SYNTHESIS_BATCH_POLICY_FIELDS).issubset(
        metadata
    )
    if (
        phase != "synthesis"
        or not version_fields_present
        or (
            bool(set(_SYNTHESIS_BATCH_POLICY_FIELDS) & set(metadata))
            != batch_policy_fields_present
        )
        or isinstance(
            metadata["synthesis_evidence_contract_version"],
            bool,
        )
        or not isinstance(
            metadata["synthesis_evidence_contract_version"],
            (int, str),
        )
        or (
            isinstance(
                metadata["synthesis_evidence_contract_version"],
                int,
            )
            and metadata["synthesis_evidence_contract_version"] < 1
        )
        or (
            isinstance(
                metadata["synthesis_evidence_contract_version"],
                str,
            )
            and not re.fullmatch(
                r"[A-Za-z0-9_.-]{1,64}",
                metadata["synthesis_evidence_contract_version"],
            )
        )
        or not isinstance(metadata["synthesis_prompt_version"], str)
        or not re.fullmatch(
            r"[A-Za-z0-9_.-]{1,64}",
            metadata["synthesis_prompt_version"],
        )
    ):
        raise ValueError("Synthesis request version metadata is invalid.")
    if batch_policy_fields_present and (
        not isinstance(metadata["synthesis_batch_policy_version"], str)
        or not re.fullmatch(
            r"[A-Za-z0-9_.-]{1,64}",
            metadata["synthesis_batch_policy_version"],
        )
        or isinstance(
            metadata["synthesis_max_candidates_per_batch"],
            bool,
        )
        or not isinstance(
            metadata["synthesis_max_candidates_per_batch"],
            int,
        )
        or not (
            1
            <= metadata["synthesis_max_candidates_per_batch"]
            <= 500
        )
    ):
        raise ValueError("Synthesis batch policy metadata is invalid.")
    return metadata


def _metadata_matches_state(state: dict, metadata: dict) -> bool:
    return all(
        state.get(field) in (None, value)
        for field, value in metadata.items()
    )


def _canonical_json(value: dict) -> bytes:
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


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Knowledge extraction state contains duplicate JSON keys.")
        result[key] = value
    return result


def _reject_non_finite(value):
    raise ValueError("Knowledge extraction state contains a non-finite JSON value.")


def find_unresolved_synthesis_requests(output_dir: str | Path) -> list[dict]:
    requested_root = Path(output_dir)
    if not requested_root.exists():
        return []
    if _is_reparse_point(requested_root) or not requested_root.is_dir():
        raise ValueError("Knowledge extraction output directory is invalid.")
    probe = object.__new__(KnowledgeExtractionLedger)
    probe.root = requested_root.resolve(strict=False)
    run_record = probe._load_json("run.json")
    if run_record is None:
        if any(probe.root.glob("*.intent.json")):
            raise ValueError("Knowledge extraction intents have no run record.")
        return []
    identity = run_record.get("identity")
    if not isinstance(identity, dict):
        raise ValueError("Knowledge extraction run identity is invalid.")
    ledger = KnowledgeExtractionLedger(probe.root, identity)
    if (
        run_record.get("schema_version") != 1
        or run_record.get("run_id") != ledger.run_id
    ):
        raise ValueError("Knowledge extraction run identity is invalid.")
    complete = ledger._load_json("complete.json")
    if complete is not None:
        artifacts = complete.get("artifacts")
        expected_artifacts = {
            "Glossary_draft.json",
            "STORY_SUMMARY_draft.md",
            "KNOWLEDGE_PROVENANCE_draft.json",
        }
        if (
            complete.get("schema_version") != 1
            or complete.get("run_id") != ledger.run_id
            or complete.get("status") != "completed"
            or not isinstance(artifacts, dict)
            or set(artifacts) != expected_artifacts
            or any(
                not isinstance(digest, str)
                or not re.fullmatch(r"[0-9a-f]{64}", digest)
                for digest in artifacts.values()
            )
        ):
            raise ValueError("Knowledge extraction completion record is invalid.")
        for name, expected_digest in artifacts.items():
            artifact_path = resolve_child_path(str(ledger.root), name)
            digest = hashlib.sha256()
            with open_regular_file(artifact_path, binary=True) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            if digest.hexdigest() != expected_digest:
                raise ValueError(
                    "Knowledge extraction completion artifact digest is invalid."
                )
        return []
    base_request_ids = set()
    for path in ledger.root.glob("synthesis-*.intent.json"):
        request_id = path.name[: -len(".intent.json")]
        match = _SYNTHESIS_REQUEST_ID.fullmatch(request_id)
        if match is None:
            raise ValueError("Synthesis attempt filename is invalid.")
        base_request_ids.add(match.group(1))
    unresolved = []
    for base_request_id in sorted(base_request_ids):
        next_request_id, parent_request_id = ledger.next_synthesis_attempt(
            base_request_id,
            retry_checkpointed_failure=True,
        )
        has_next_intent = (
            ledger._load_json(f"{next_request_id}.intent.json") is not None
        )
        if has_next_intent:
            if ledger._load_json(f"{next_request_id}.revalidation.json") is not None:
                unresolved.append(
                    {
                        "request_id": next_request_id,
                        "status": "checkpoint_revalidated",
                    }
                )
            continue
        if parent_request_id is None:
            continue
        failure = ledger._load_json(f"{parent_request_id}.failure.json")
        unresolved.append(
            {
                "request_id": parent_request_id,
                "status": (
                    failure.get("status", "sent_unknown")
                    if failure is not None
                    else "sent_unknown"
                ),
            }
        )
    return unresolved


def _safe_http_status(error: Exception) -> int | None:
    for attribute in ("status_code", "response", "code"):
        try:
            value = getattr(error, attribute, None)
            if attribute == "response":
                value = getattr(value, "status_code", None)
        except Exception:
            continue
        if type(value) is int and 100 <= value <= 599:
            return value
    return None


def _valid_provider_response_id(value: object) -> bool:
    return isinstance(value, str) and _PROVIDER_RESPONSE_ID.fullmatch(value) is not None


def _safe_provider_response_id(response: object) -> str | None:
    try:
        value = getattr(response, "id", None)
    except Exception:
        return None
    if _valid_provider_response_id(value):
        return value
    return None


def _is_reparse_point(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (callable(is_junction) and is_junction())


@contextmanager
def _lock_file(lock_path: Path, active_message: str):
    if _is_reparse_point(lock_path):
        raise ValueError("Knowledge execution lock must not be a reparse point.")
    descriptor = os.open(
        lock_path,
        os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0),
        0o600,
    )
    locked = False
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError("Knowledge execution lock must be a regular file.")
        if os.name == "nt":
            import msvcrt

            os.lseek(descriptor, 0, os.SEEK_SET)
            try:
                msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                if exc.errno == errno.EACCES or getattr(exc, "winerror", None) == 33:
                    raise ValueError(active_message) from exc
                raise
        else:
            import fcntl

            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                if exc.errno in {
                    errno.EACCES,
                    errno.EAGAIN,
                    getattr(errno, "EWOULDBLOCK", errno.EAGAIN),
                }:
                    raise ValueError(active_message) from exc
                raise
        locked = True
        yield
    finally:
        if locked:
            if os.name == "nt":
                import msvcrt

                os.lseek(descriptor, 0, os.SEEK_SET)
                msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


@contextmanager
def _lock_request(root: Path, run_id: str):
    with _lock_file(
        root / f".knowledge-extraction-{run_id}.lock",
        "An identical knowledge extraction request is active.",
    ):
        yield


@contextmanager
def lock_knowledge_review(root: str | Path, run_id: str):
    if not isinstance(run_id, str) or not re.fullmatch(r"[0-9a-f]{64}", run_id):
        raise ValueError("Knowledge review run identity is invalid.")
    with _lock_file(
        Path(root) / f".knowledge-ai-review-{run_id}.lock",
        "An identical knowledge review run is active.",
    ):
        yield


class KnowledgeExtractionLedger:
    """Bind checkpoints to one exact plan and refuse uncertain request replay."""

    def __init__(self, output_dir: str | Path, identity: dict):
        if not isinstance(identity, dict):
            raise ValueError("Knowledge extraction run identity must be an object.")
        requested_root = Path(output_dir)
        if _is_reparse_point(requested_root):
            raise ValueError("Knowledge extraction output directory must not be a link.")
        self.root = requested_root.resolve(strict=False)
        self.identity = {
            **identity,
            "schema_version": 1,
        }
        self.run_id = hashlib.sha256(_canonical_json(self.identity)).hexdigest()
        self.created_at_utc = None

    def adopt_legacy_system_prompt_identity_for_new_retry(
        self,
        expected_legacy_prompt_sha256: str,
    ) -> bool:
        if not isinstance(expected_legacy_prompt_sha256, str) or not re.fullmatch(
            r"[0-9a-f]{64}", expected_legacy_prompt_sha256
        ):
            raise ValueError("Legacy synthesis prompt identity is invalid.")
        existing = self._load_json("run.json")
        if existing is None:
            return False
        legacy_identity = {
            **self.identity,
            "system_prompt_sha256": expected_legacy_prompt_sha256,
        }
        if existing.get("identity") != legacy_identity:
            return False
        legacy_run_id = hashlib.sha256(
            _canonical_json(legacy_identity)
        ).hexdigest()
        if (
            existing.get("schema_version") != 1
            or existing.get("run_id") != legacy_run_id
            or not isinstance(existing.get("created_at_utc"), str)
        ):
            raise ValueError("Legacy synthesis run identity is invalid.")
        self.identity = legacy_identity
        self.run_id = legacy_run_id
        self.created_at_utc = existing["created_at_utc"]
        return True

    @property
    def run_record(self) -> dict:
        return {
            "schema_version": 1,
            "run_id": self.run_id,
            "identity": self.identity,
            "created_at_utc": self.created_at_utc,
        }

    def _adopt_or_create_run_record(self) -> None:
        existing = self._load_json("run.json")
        if existing is not None:
            if (
                existing.get("schema_version") != 1
                or existing.get("run_id") != self.run_id
                or existing.get("identity") != self.identity
                or not isinstance(existing.get("created_at_utc"), str)
            ):
                raise ValueError(
                    "Knowledge extraction output directory belongs to a different run."
                )
            self.created_at_utc = existing["created_at_utc"]
            return
        self.created_at_utc = datetime.now(timezone.utc).isoformat()
        self._create_or_match("run.json", self.run_record)

    def validate_output_directory(self, artifact_names: tuple[str, ...]) -> None:
        if not self.root.exists():
            return
        if _is_reparse_point(self.root) or not self.root.is_dir():
            raise ValueError("Knowledge extraction output directory is invalid.")
        names = {path.name for path in self.root.iterdir()}
        lock_name = f".knowledge-extraction-{self.run_id}.lock"
        run_record = self._load_json("run.json")
        if run_record is None:
            if names - {lock_name}:
                raise FileExistsError(
                    "Knowledge extraction output directory is not an empty run directory."
                )
            return
        if (
            run_record.get("schema_version") != 1
            or run_record.get("run_id") != self.run_id
            or run_record.get("identity") != self.identity
            or not isinstance(run_record.get("created_at_utc"), str)
        ):
            raise ValueError(
                "Knowledge extraction output directory belongs to a different run."
            )
        self.created_at_utc = run_record["created_at_utc"]
        allowed = {
            "run.json",
            "complete.json",
            lock_name,
            *artifact_names,
        }
        for name in names:
            if name in allowed:
                path = self.root / name
                if _is_reparse_point(path) or not path.is_file():
                    raise ValueError("Knowledge extraction artifact is invalid.")
                continue
            if (
                name.endswith(".intent.json")
                or name.endswith(".checkpoint.json")
                or name.endswith(".failure.json")
                or name.endswith(".revalidation.json")
            ):
                if not re.fullmatch(
                    r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\."
                    r"(?:intent|checkpoint|failure|revalidation)\.json",
                    name,
                ):
                    raise ValueError("Knowledge extraction state filename is invalid.")
                path = self.root / name
                if _is_reparse_point(path) or not path.is_file():
                    raise ValueError("Knowledge extraction state file is invalid.")
                continue
            raise ValueError("Knowledge extraction output contains an unknown file.")

    def mark_complete(self, artifact_sha256: dict[str, str]) -> None:
        record = {
            "schema_version": 1,
            "run_id": self.run_id,
            "status": "completed",
            "artifacts": artifact_sha256,
        }
        with _lock_request(self.root, self.run_id):
            self._create_or_match("complete.json", record)

    def _load_json(self, filename: str) -> dict | None:
        path = resolve_child_path(
            str(self.root),
            filename,
            allow_missing=True,
        )
        if not path.exists() and not path.is_symlink():
            return None
        if _is_reparse_point(path) or not path.is_file():
            raise ValueError("Knowledge extraction state must be a regular file.")
        with open_regular_file(path, binary=True) as stream:
            content = stream.read(_MAX_STATE_BYTES + 1)
        if len(content) > _MAX_STATE_BYTES:
            raise ValueError("Knowledge extraction state exceeds the size limit.")
        try:
            value = json.loads(
                content.decode("utf-8"),
                object_pairs_hook=_reject_duplicate_keys,
                parse_constant=_reject_non_finite,
            )
        except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
            raise ValueError("Knowledge extraction state is invalid JSON.") from exc
        if not isinstance(value, dict):
            raise ValueError("Knowledge extraction state must be a JSON object.")
        return value

    def request_intent_count(self) -> int:
        if not self.root.exists():
            return 0
        if _is_reparse_point(self.root) or not self.root.is_dir():
            raise ValueError("Knowledge extraction output directory is invalid.")
        count = 0
        for path in self.root.glob("*.intent.json"):
            request_id = path.name[: -len(".intent.json")]
            if not _REQUEST_ID.fullmatch(request_id):
                raise ValueError("Knowledge extraction state filename is invalid.")
            intent = self._load_json(path.name)
            if (
                intent is None
                or intent.get("schema_version") != 1
                or intent.get("run_id") != self.run_id
                or intent.get("request_id") != request_id
                or not isinstance(intent.get("phase"), str)
                or not intent["phase"]
                or not isinstance(intent.get("request_sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", intent["request_sha256"])
            ):
                raise ValueError("Knowledge extraction intent is invalid.")
            count += 1
        return count

    def has_checkpoint(self, request_id: str, *, phase: str) -> bool:
        checkpoint = self._load_json(f"{request_id}.checkpoint.json")
        if checkpoint is None:
            return False
        if (
            checkpoint.get("schema_version") != 1
            or checkpoint.get("run_id") != self.run_id
            or checkpoint.get("request_id") != request_id
            or checkpoint.get("phase") != phase
        ):
            raise ValueError("Knowledge extraction checkpoint does not match this request.")
        return True

    def next_synthesis_attempt(
        self,
        request_id: str,
        *,
        retry_checkpointed_failure: bool = False,
        revalidate_checkpointed_failure: bool = False,
    ) -> tuple[str, str | None]:
        match = _SYNTHESIS_REQUEST_ID.fullmatch(request_id)
        if match is None or match.group(2) is not None:
            raise ValueError("Full-book synthesis request ID is invalid.")
        if (
            not isinstance(retry_checkpointed_failure, bool)
            or not isinstance(revalidate_checkpointed_failure, bool)
            or (retry_checkpointed_failure and revalidate_checkpointed_failure)
        ):
            raise ValueError("Synthesis checkpoint recovery options are invalid.")
        base_request_id = match.group(1)
        previous_request_id = None
        attempt_number = 0
        while True:
            current_request_id = (
                base_request_id
                if attempt_number == 0
                else f"{base_request_id}-retry-{attempt_number:04d}"
            )
            intent = self._load_json(f"{current_request_id}.intent.json")
            checkpoint = self._load_json(
                f"{current_request_id}.checkpoint.json"
            )
            failure = self._load_json(f"{current_request_id}.failure.json")
            revalidation = self._load_json(
                f"{current_request_id}.revalidation.json"
            )
            if intent is None:
                if (
                    checkpoint is not None
                    or failure is not None
                    or revalidation is not None
                ):
                    raise ValueError(
                        "Synthesis attempt state exists without a matching intent."
                    )
                if revalidate_checkpointed_failure:
                    raise ValueError(
                        "Checkpoint-only synthesis revalidation requires an existing response checkpoint."
                    )
                if previous_request_id is None:
                    return current_request_id, None
                return current_request_id, previous_request_id
            if (
                intent.get("schema_version") != 1
                or intent.get("run_id") != self.run_id
                or intent.get("request_id") != current_request_id
                or intent.get("phase") != "synthesis"
                or intent.get("supersedes_request_id") != previous_request_id
                or not isinstance(intent.get("request_sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", intent["request_sha256"])
            ):
                raise ValueError("Synthesis attempt lineage is invalid.")
            if checkpoint is not None:
                if (
                    checkpoint.get("schema_version") != 1
                    or checkpoint.get("run_id") != self.run_id
                    or checkpoint.get("request_id") != current_request_id
                    or checkpoint.get("phase") != "synthesis"
                    or checkpoint.get("request_sha256")
                    != intent.get("request_sha256")
                    or checkpoint.get("supersedes_request_id")
                    != previous_request_id
                    or not isinstance(checkpoint.get("response_text"), str)
                    or checkpoint.get("response_sha256")
                    != hashlib.sha256(
                        checkpoint.get("response_text", "").encode("utf-8")
                    ).hexdigest()
                ):
                    raise ValueError("Synthesis checkpoint lineage is invalid.")
                next_request_id = (
                    f"{base_request_id}-retry-{attempt_number + 1:04d}"
                )
                next_state_exists = any(
                    self._load_json(f"{next_request_id}.{suffix}.json")
                    is not None
                    for suffix in ("intent", "checkpoint", "failure")
                )
                if failure is None:
                    if next_state_exists or revalidation is not None:
                        raise ValueError(
                            "Synthesis retry exists after a completed checkpoint."
                        )
                    return current_request_id, previous_request_id
                if revalidation is not None:
                    self._validate_checkpoint_revalidation(
                        current_request_id,
                        intent=intent,
                        checkpoint=checkpoint,
                        failure=failure,
                        revalidation=revalidation,
                    )
                    if next_state_exists:
                        raise ValueError(
                            "Synthesis retry exists after a locally validated checkpoint."
                        )
                    if (
                        revalidate_checkpointed_failure
                        or retry_checkpointed_failure
                    ):
                        return current_request_id, previous_request_id
                    previous_request_id = current_request_id
                    attempt_number += 1
                    if attempt_number > 9999:
                        raise ValueError(
                            "Full-book synthesis retry limit was exceeded."
                        )
                    continue
                if (
                    failure.get("schema_version") != 1
                    or failure.get("run_id") != self.run_id
                    or failure.get("request_id") != current_request_id
                    or failure.get("phase") != "synthesis"
                    or failure.get("request_sha256")
                    != intent.get("request_sha256")
                    or failure.get("supersedes_request_id")
                    != previous_request_id
                    or failure.get("status") != "response_checkpointed"
                ):
                    raise ValueError(
                        "Synthesis checkpoint failure lineage is invalid."
                    )
                if not next_state_exists:
                    if revalidate_checkpointed_failure:
                        if failure.get("status") != "response_checkpointed":
                            raise ValueError(
                                "Checkpoint-only synthesis revalidation requires a checkpointed response failure."
                            )
                        return current_request_id, previous_request_id
                    if not retry_checkpointed_failure:
                        raise ValueError(
                            "Checkpointed synthesis failure requires an explicit retry."
                        )
                    return next_request_id, current_request_id
                previous_request_id = current_request_id
                attempt_number += 1
                if attempt_number > 9999:
                    raise ValueError(
                        "Full-book synthesis retry limit was exceeded."
                    )
                continue
            if failure is not None and failure.get("status") not in {
                "sent_unknown",
                "response_received_uncheckpointed",
            }:
                raise ValueError("Synthesis failure is not eligible for retry.")
            if failure is not None and (
                failure.get("schema_version") != 1
                or failure.get("run_id") != self.run_id
                or failure.get("request_id") != current_request_id
                or failure.get("phase") != "synthesis"
                or failure.get("supersedes_request_id")
                != previous_request_id
            ):
                raise ValueError("Synthesis failure lineage is invalid.")
            if revalidate_checkpointed_failure:
                next_request_id = (
                    f"{base_request_id}-retry-{attempt_number + 1:04d}"
                )
                next_state_exists = any(
                    self._load_json(f"{next_request_id}.{suffix}.json")
                    is not None
                    for suffix in ("intent", "checkpoint", "failure")
                )
                if not next_state_exists:
                    raise ValueError(
                        "Checkpoint-only synthesis revalidation requires an existing response checkpoint."
                    )
            previous_request_id = current_request_id
            attempt_number += 1
            if attempt_number > 9999:
                raise ValueError("Full-book synthesis retry limit was exceeded.")

    def _validate_checkpoint_revalidation(
        self,
        request_id: str,
        *,
        intent: dict,
        checkpoint: dict,
        failure: dict,
        revalidation: dict,
    ) -> None:
        restored_ids = revalidation.get("restored_glossary_candidate_ids")
        if (
            revalidation.get("schema_version") != 1
            or revalidation.get("run_id") != self.run_id
            or revalidation.get("request_id") != request_id
            or revalidation.get("phase") != "synthesis"
            or revalidation.get("status") != "validated"
            or revalidation.get("request_sha256")
            != intent.get("request_sha256")
            or revalidation.get("response_sha256")
            != checkpoint.get("response_sha256")
            or revalidation.get("supersedes_request_id")
            != intent.get("supersedes_request_id")
            or failure.get("schema_version") != 1
            or failure.get("run_id") != self.run_id
            or failure.get("request_id") != request_id
            or failure.get("phase") != "synthesis"
            or failure.get("request_sha256")
            != intent.get("request_sha256")
            or failure.get("supersedes_request_id")
            != intent.get("supersedes_request_id")
            or failure.get("status") != "response_checkpointed"
            or not isinstance(revalidation.get("validated_at_utc"), str)
            or not isinstance(restored_ids, list)
            or any(
                not isinstance(value, str)
                or not re.fullmatch(
                    r"(?:B[0-9]{4}|R[0-9]{3}B[0-9]{4})-glossary-[0-9]{4}",
                    value,
                )
                for value in restored_ids
            )
            or len(set(restored_ids)) != len(restored_ids)
        ):
            raise ValueError("Synthesis checkpoint revalidation record is invalid.")

    def mark_checkpoint_revalidated(
        self,
        request_id: str,
        *,
        response_sha256: str,
        restored_glossary_candidate_ids: list[str],
    ) -> bool:
        if (
            not isinstance(request_id, str)
            or _SYNTHESIS_REQUEST_ID.fullmatch(request_id) is None
            or not isinstance(response_sha256, str)
            or not re.fullmatch(r"[0-9a-f]{64}", response_sha256)
            or not isinstance(restored_glossary_candidate_ids, list)
            or any(
                not isinstance(value, str)
                or not re.fullmatch(
                    r"(?:B[0-9]{4}|R[0-9]{3}B[0-9]{4})-glossary-[0-9]{4}",
                    value,
                )
                for value in restored_glossary_candidate_ids
            )
            or len(set(restored_glossary_candidate_ids))
            != len(restored_glossary_candidate_ids)
        ):
            raise ValueError("Synthesis checkpoint revalidation metadata is invalid.")
        with _lock_request(self.root, self.run_id):
            intent = self._load_json(f"{request_id}.intent.json")
            checkpoint = self._load_json(f"{request_id}.checkpoint.json")
            failure = self._load_json(f"{request_id}.failure.json")
            if failure is None:
                return False
            if (
                intent is None
                or checkpoint is None
                or intent.get("phase") != "synthesis"
                or intent.get("schema_version") != 1
                or intent.get("run_id") != self.run_id
                or intent.get("request_id") != request_id
                or checkpoint.get("phase") != "synthesis"
                or checkpoint.get("schema_version") != 1
                or checkpoint.get("run_id") != self.run_id
                or checkpoint.get("request_id") != request_id
                or failure.get("phase") != "synthesis"
                or failure.get("schema_version") != 1
                or failure.get("run_id") != self.run_id
                or failure.get("request_id") != request_id
                or failure.get("status") != "response_checkpointed"
                or checkpoint.get("response_sha256") != response_sha256
                or checkpoint.get("request_sha256")
                != intent.get("request_sha256")
                or failure.get("request_sha256")
                != intent.get("request_sha256")
                or checkpoint.get("supersedes_request_id")
                != intent.get("supersedes_request_id")
                or failure.get("supersedes_request_id")
                != intent.get("supersedes_request_id")
            ):
                raise ValueError(
                    "Synthesis checkpoint cannot be marked as locally revalidated."
                )
            value = {
                "schema_version": 1,
                "run_id": self.run_id,
                "request_id": request_id,
                "phase": "synthesis",
                "status": "validated",
                "request_sha256": intent["request_sha256"],
                "response_sha256": response_sha256,
                "supersedes_request_id": intent.get(
                    "supersedes_request_id"
                ),
                "restored_glossary_candidate_ids": sorted(
                    restored_glossary_candidate_ids
                ),
                "validated_at_utc": datetime.now(timezone.utc).isoformat(),
            }
            filename = f"{request_id}.revalidation.json"
            existing = self._load_json(filename)
            if existing is not None:
                comparable = {
                    key: value[key]
                    for key in value
                    if key != "validated_at_utc"
                }
                existing_comparable = {
                    key: existing.get(key)
                    for key in comparable
                }
                self._validate_checkpoint_revalidation(
                    request_id,
                    intent=intent,
                    checkpoint=checkpoint,
                    failure=failure,
                    revalidation=existing,
                )
                if existing_comparable != comparable:
                    raise ValueError(
                        "Synthesis checkpoint revalidation exists with different content."
                    )
                return True
            self._create_or_match(filename, value)
            return False

    def _validate_superseding_request(
        self,
        request_id: str,
        *,
        phase: str,
        supersedes_request_id: str | None,
        allow_checkpointed_parent: bool,
    ) -> None:
        if supersedes_request_id is None:
            return
        child = _SYNTHESIS_REQUEST_ID.fullmatch(request_id)
        parent = _SYNTHESIS_REQUEST_ID.fullmatch(supersedes_request_id)
        if (
            phase != "synthesis"
            or child is None
            or parent is None
            or child.group(1) != parent.group(1)
            or int(child.group(2) or "0") != int(parent.group(2) or "0") + 1
        ):
            raise ValueError("Knowledge extraction retry lineage is invalid.")
        parent_intent = self._load_json(
            f"{supersedes_request_id}.intent.json"
        )
        parent_checkpoint = self._load_json(
            f"{supersedes_request_id}.checkpoint.json"
        )
        parent_failure = self._load_json(
            f"{supersedes_request_id}.failure.json"
        )
        if (
            parent_intent is None
            or parent_intent.get("schema_version") != 1
            or parent_intent.get("run_id") != self.run_id
            or parent_intent.get("request_id") != supersedes_request_id
            or parent_intent.get("phase") != "synthesis"
            or not isinstance(parent_intent.get("request_sha256"), str)
            or not re.fullmatch(
                r"[0-9a-f]{64}", parent_intent["request_sha256"]
            )
        ):
            raise ValueError("Knowledge extraction retry parent is invalid.")
        if parent_checkpoint is not None:
            response_text = parent_checkpoint.get("response_text")
            checkpointed_failure = (
                allow_checkpointed_parent
                and parent_failure is not None
                and parent_failure.get("status") == "response_checkpointed"
            )
            if (
                not checkpointed_failure
                or parent_checkpoint.get("schema_version") != 1
                or parent_checkpoint.get("run_id") != self.run_id
                or parent_checkpoint.get("request_id") != supersedes_request_id
                or parent_checkpoint.get("phase") != "synthesis"
                or parent_checkpoint.get("request_sha256")
                != parent_intent.get("request_sha256")
                or parent_checkpoint.get("supersedes_request_id")
                != parent_intent.get("supersedes_request_id")
                or not isinstance(response_text, str)
                or parent_checkpoint.get("response_sha256")
                != hashlib.sha256(response_text.encode("utf-8")).hexdigest()
                or parent_failure.get("schema_version") != 1
                or parent_failure.get("run_id") != self.run_id
                or parent_failure.get("request_id") != supersedes_request_id
                or parent_failure.get("phase") != "synthesis"
                or parent_failure.get("request_sha256")
                != parent_intent.get("request_sha256")
                or parent_failure.get("supersedes_request_id")
                != parent_intent.get("supersedes_request_id")
            ):
                raise ValueError(
                    "Knowledge extraction retry parent is not an explicitly retryable checkpoint."
                )
        elif parent_failure is not None and (
            parent_failure.get("schema_version") != 1
            or parent_failure.get("run_id") != self.run_id
            or parent_failure.get("request_id") != supersedes_request_id
            or parent_failure.get("phase") != "synthesis"
            or parent_failure.get("request_sha256")
            != parent_intent.get("request_sha256")
            or parent_failure.get("supersedes_request_id")
            != parent_intent.get("supersedes_request_id")
            or parent_failure.get("status")
            not in {"sent_unknown", "response_received_uncheckpointed"}
        ):
            raise ValueError("Knowledge extraction retry parent is not unresolved.")

    def _create_or_match(self, filename: str, value: dict) -> bool:
        content = _canonical_json(value)
        if len(content) > _MAX_STATE_BYTES:
            raise ValueError("Knowledge extraction state exceeds the size limit.")
        existing = self._load_json(filename)
        if existing is not None:
            if _canonical_json(existing) != content:
                raise ValueError(
                    "Knowledge extraction state exists with different content."
                )
            return True
        try:
            write_new_child_bytes_atomically(str(self.root), filename, content)
            return False
        except FileExistsError:
            existing = self._load_json(filename)
            if existing is None or _canonical_json(existing) != content:
                raise ValueError(
                    "Knowledge extraction state exists with different content."
                )
            return True

    async def execute(
        self,
        request_id: str,
        *,
        phase: str,
        model_id: str,
        request_payload: dict,
        provider_call: Callable[[], Awaitable[object]],
        validate_response: Callable[[str, object, object], object],
        pre_request_check: Callable[[], object] | None = None,
        supersedes_request_id: str | None = None,
        request_timeout_seconds: float | None = None,
        allow_checkpointed_parent: bool = False,
        checkpoint_only: bool = False,
    ) -> tuple[object, dict]:
        if checkpoint_only and (
            not self.root.exists() or self._load_json("run.json") is None
        ):
            raise ValueError(
                "Checkpoint-only execution requires an existing extraction run."
            )
        if not isinstance(request_id, str) or not _REQUEST_ID.fullmatch(request_id):
            raise ValueError("Knowledge extraction request ID is invalid.")
        if not isinstance(phase, str) or not phase:
            raise ValueError("Knowledge extraction phase is required.")
        if not isinstance(model_id, str) or not model_id.strip():
            raise ValueError("Knowledge extraction request model is required.")
        if request_timeout_seconds is not None and (
            isinstance(request_timeout_seconds, bool)
            or not isinstance(request_timeout_seconds, (int, float))
            or not math.isfinite(request_timeout_seconds)
            or request_timeout_seconds <= 0
        ):
            raise ValueError("Knowledge extraction request timeout is invalid.")
        if not isinstance(allow_checkpointed_parent, bool):
            raise ValueError("Checkpointed-parent retry option must be boolean.")
        if not isinstance(checkpoint_only, bool):
            raise ValueError("Checkpoint-only execution option must be boolean.")
        self._validate_superseding_request(
            request_id,
            phase=phase,
            supersedes_request_id=supersedes_request_id,
            allow_checkpointed_parent=allow_checkpointed_parent,
        )
        synthesis_metadata = _synthesis_request_metadata(
            phase,
            request_payload,
        )
        digest_payload = {
            "run_id": self.run_id,
            "request_id": request_id,
            "phase": phase,
            "model_id": model_id,
            "request_payload": request_payload,
        }
        if supersedes_request_id is not None:
            digest_payload["supersedes_request_id"] = supersedes_request_id
        if request_timeout_seconds is not None:
            digest_payload["request_timeout_seconds"] = request_timeout_seconds
        request_digest = hashlib.sha256(_canonical_json(digest_payload)).hexdigest()
        intent_name = f"{request_id}.intent.json"
        checkpoint_name = f"{request_id}.checkpoint.json"
        self.root.mkdir(parents=True, exist_ok=True)
        if _is_reparse_point(self.root):
            raise ValueError("Knowledge extraction output directory must not be a link.")

        with _lock_request(self.root, self.run_id):
            existing_run = self._load_json("run.json")
            if existing_run is None:
                names = {path.name for path in self.root.iterdir()}
                lock_name = f".knowledge-extraction-{self.run_id}.lock"
                if names - {lock_name}:
                    raise FileExistsError(
                        "Knowledge extraction output directory is not an empty run directory."
                    )
            self._adopt_or_create_run_record()
            checkpoint = self._load_json(checkpoint_name)
            if checkpoint is not None:
                existing_intent = self._load_json(intent_name)
                if (
                    existing_intent is None
                    or existing_intent.get("schema_version") != 1
                    or existing_intent.get("run_id") != self.run_id
                    or existing_intent.get("request_id") != request_id
                    or existing_intent.get("phase") != phase
                    or existing_intent.get("request_sha256") != request_digest
                    or existing_intent.get("supersedes_request_id")
                    != supersedes_request_id
                    or not _metadata_matches_state(
                        existing_intent,
                        synthesis_metadata,
                    )
                    or checkpoint.get("schema_version") != 1
                    or checkpoint.get("run_id") != self.run_id
                    or checkpoint.get("request_id") != request_id
                    or checkpoint.get("phase") != phase
                    or checkpoint.get("request_sha256") != request_digest
                    or checkpoint.get("supersedes_request_id")
                    != supersedes_request_id
                    or checkpoint.get("request_timeout_seconds")
                    != request_timeout_seconds
                    or not _metadata_matches_state(
                        checkpoint,
                        synthesis_metadata,
                    )
                ):
                    raise ValueError(
                        "Knowledge extraction checkpoint does not match this request."
                    )
                response_text = checkpoint.get("response_text")
                finish_reason = checkpoint.get("finish_reason")
                reported_prompt_tokens = checkpoint.get("reported_prompt_tokens")
                if (
                    not isinstance(response_text, str)
                    or len(response_text.encode("utf-8")) > _MAX_RESPONSE_BYTES
                    or checkpoint.get("response_sha256")
                    != hashlib.sha256(response_text.encode("utf-8")).hexdigest()
                    or (
                        "provider_response_id" in checkpoint
                        and checkpoint["provider_response_id"] is not None
                        and not _valid_provider_response_id(
                            checkpoint["provider_response_id"]
                        )
                    )
                ):
                    raise ValueError(
                        "Knowledge extraction checkpoint response is invalid."
                    )
                if pre_request_check is not None:
                    pre_request_check()
                validated = validate_response(
                    response_text,
                    finish_reason,
                    reported_prompt_tokens,
                )
                return validated, {
                    "reported_prompt_tokens": reported_prompt_tokens,
                    "response_sha256": checkpoint["response_sha256"],
                    "reused": True,
                }

            if checkpoint_only:
                raise ValueError(
                    "Checkpoint-only execution requires an existing response checkpoint."
                )

            intent = self._load_json(intent_name)
            if intent is not None:
                if (
                    intent.get("schema_version") != 1
                    or intent.get("run_id") != self.run_id
                    or intent.get("request_id") != request_id
                    or intent.get("phase") != phase
                    or intent.get("request_sha256") != request_digest
                    or intent.get("supersedes_request_id")
                    != supersedes_request_id
                    or not _metadata_matches_state(
                        intent,
                        synthesis_metadata,
                    )
                ):
                    raise ValueError(
                        "Knowledge extraction intent does not match this request."
                    )
                raise ValueError(
                    "Knowledge extraction request may have been sent; "
                    "automatic resend is refused."
                )

            if pre_request_check is not None:
                pre_request_check()

            intent = {
                "schema_version": 1,
                "run_id": self.run_id,
                "request_id": request_id,
                "phase": phase,
                "model_id": model_id,
                "request_sha256": request_digest,
                "status": "sent_unknown",
                "created_at_utc": datetime.now(timezone.utc).isoformat(),
            }
            if supersedes_request_id is not None:
                intent["supersedes_request_id"] = supersedes_request_id
            if request_timeout_seconds is not None:
                intent["request_timeout_seconds"] = request_timeout_seconds
            intent.update(synthesis_metadata)
            self._create_or_match(intent_name, intent)
            response_received = False
            checkpoint_saved = False
            try:
                response = await provider_call()
                response_received = True
                choices = getattr(response, "choices", None)
                if not isinstance(choices, (list, tuple)) or len(choices) != 1:
                    raise ValueError(
                        "Knowledge extraction provider returned an invalid response."
                    )
                choice = choices[0]
                finish_reason = getattr(choice, "finish_reason", None)
                message = getattr(choice, "message", None)
                response_text = getattr(message, "content", None)
                if not isinstance(response_text, str):
                    raise ValueError(
                        "Knowledge extraction provider returned no text response."
                    )
                response_bytes = response_text.encode("utf-8")
                if len(response_bytes) > _MAX_RESPONSE_BYTES:
                    raise ValueError(
                        "Knowledge extraction response exceeds the size limit."
                    )
                usage = getattr(response, "usage", None)
                reported_prompt_tokens = getattr(usage, "prompt_tokens", None)
                response_sha256 = hashlib.sha256(response_bytes).hexdigest()
                checkpoint = {
                    "schema_version": 1,
                    "run_id": self.run_id,
                    "request_id": request_id,
                    "phase": phase,
                    "request_sha256": request_digest,
                    "response_text": response_text,
                    "response_sha256": response_sha256,
                    "finish_reason": finish_reason,
                    "reported_prompt_tokens": reported_prompt_tokens,
                }
                if supersedes_request_id is not None:
                    checkpoint["supersedes_request_id"] = (
                        supersedes_request_id
                    )
                if request_timeout_seconds is not None:
                    checkpoint["request_timeout_seconds"] = (
                        request_timeout_seconds
                    )
                checkpoint.update(synthesis_metadata)
                provider_response_id = _safe_provider_response_id(response)
                if provider_response_id is not None:
                    checkpoint["provider_response_id"] = provider_response_id
                self._create_or_match(checkpoint_name, checkpoint)
                checkpoint_saved = True
                validated = validate_response(
                    response_text,
                    finish_reason,
                    reported_prompt_tokens,
                )
                return validated, {
                    "reported_prompt_tokens": reported_prompt_tokens,
                    "response_sha256": response_sha256,
                    "reused": False,
                }
            except Exception as exc:
                failure = {
                    "schema_version": 1,
                    "run_id": self.run_id,
                    "request_id": request_id,
                    "phase": phase,
                    "model_id": model_id,
                    "request_sha256": request_digest,
                    "status": "sent_unknown",
                    "error_type": type(exc).__name__[:128],
                    "created_at_utc": datetime.now(timezone.utc).isoformat(),
                }
                if supersedes_request_id is not None:
                    failure["supersedes_request_id"] = supersedes_request_id
                if request_timeout_seconds is not None:
                    failure["request_timeout_seconds"] = (
                        request_timeout_seconds
                    )
                failure.update(synthesis_metadata)
                http_status = _safe_http_status(exc)
                if checkpoint_saved:
                    failure["status"] = "response_checkpointed"
                elif response_received or http_status is not None:
                    failure["status"] = "response_received_uncheckpointed"
                if http_status is not None:
                    failure["http_status"] = http_status
                self._create_or_match(f"{request_id}.failure.json", failure)
                raise
