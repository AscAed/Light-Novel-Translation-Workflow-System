"""Recoverable local execution state for bounded knowledge extraction."""

import errno
import hashlib
import json
import os
import re
import stat
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Awaitable, Callable

from utils import open_regular_file, resolve_child_path, write_new_child_bytes_atomically


_REQUEST_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_MAX_STATE_BYTES = 4 * 1024 * 1024
_MAX_RESPONSE_BYTES = 2 * 1024 * 1024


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
            if name.endswith(".intent.json") or name.endswith(".checkpoint.json"):
                if not re.fullmatch(
                    r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\."
                    r"(?:intent|checkpoint)\.json",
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
    ) -> tuple[object, dict]:
        if not isinstance(request_id, str) or not _REQUEST_ID.fullmatch(request_id):
            raise ValueError("Knowledge extraction request ID is invalid.")
        if not isinstance(phase, str) or not phase:
            raise ValueError("Knowledge extraction phase is required.")
        if not isinstance(model_id, str) or not model_id.strip():
            raise ValueError("Knowledge extraction request model is required.")
        request_digest = hashlib.sha256(
            _canonical_json(
                {
                    "run_id": self.run_id,
                    "request_id": request_id,
                    "phase": phase,
                    "model_id": model_id,
                    "request_payload": request_payload,
                }
            )
        ).hexdigest()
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
                if (
                    checkpoint.get("schema_version") != 1
                    or checkpoint.get("run_id") != self.run_id
                    or checkpoint.get("request_id") != request_id
                    or checkpoint.get("phase") != phase
                    or checkpoint.get("request_sha256") != request_digest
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
                ):
                    raise ValueError(
                        "Knowledge extraction checkpoint response is invalid."
                    )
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

            intent = self._load_json(intent_name)
            if intent is not None:
                if (
                    intent.get("schema_version") != 1
                    or intent.get("run_id") != self.run_id
                    or intent.get("request_id") != request_id
                    or intent.get("phase") != phase
                    or intent.get("request_sha256") != request_digest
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
            self._create_or_match(intent_name, intent)
            response = await provider_call()
            choices = getattr(response, "choices", None)
            if not isinstance(choices, (list, tuple)) or len(choices) != 1:
                raise ValueError("Knowledge extraction provider returned an invalid response.")
            choice = choices[0]
            finish_reason = getattr(choice, "finish_reason", None)
            message = getattr(choice, "message", None)
            response_text = getattr(message, "content", None)
            if not isinstance(response_text, str):
                raise ValueError("Knowledge extraction provider returned no text response.")
            response_bytes = response_text.encode("utf-8")
            if len(response_bytes) > _MAX_RESPONSE_BYTES:
                raise ValueError("Knowledge extraction response exceeds the size limit.")
            usage = getattr(response, "usage", None)
            reported_prompt_tokens = getattr(usage, "prompt_tokens", None)
            validated = validate_response(
                response_text,
                finish_reason,
                reported_prompt_tokens,
            )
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
            self._create_or_match(checkpoint_name, checkpoint)
            return validated, {
                "reported_prompt_tokens": reported_prompt_tokens,
                "response_sha256": response_sha256,
                "reused": False,
            }
