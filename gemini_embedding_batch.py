"""Resumable, inline Google Gemini Embedding 2 batch candidate generation."""

from contextlib import AbstractContextManager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import uuid

from embedding_provider import (
    GEMINI_EMBEDDING_MODEL,
    _embedding_response_reports_truncation,
    _gemini_embed_options,
    _gemini_embedding_content,
    _validated_vector,
    embedding_identity_for_vector,
    is_valid_gemini_embedding_dimensionality,
    is_compatible_embedding,
    validate_gemini_embedding_2_input_tokens,
    validate_embedding_request,
)
from utils import (
    open_regular_file,
    parse_api_timeout,
    write_bytes_atomically,
    write_new_child_bytes_atomically,
)


STATE_SCHEMA = "translatorai.gemini-embedding-batch-state.v1"
_MAX_STATE_BYTES = 128 * 1024
_SHA256 = re.compile(r"[a-f0-9]{64}\Z")
_JOB_NAME = re.compile(r"[A-Za-z0-9._/-]{1,512}\Z")
_STATE_FIELDS = {
    "schema",
    "status",
    "display_name",
    "job_name",
    "model",
    "output_dimensionality",
    "google_data_tier",
    "request_sha256",
    "source_tm_sha256",
    "source_manifest_sha256",
    "output_filename",
    "item_count",
    "chapter_count",
    "pair_count",
    "created_at",
    "output_sha256",
}


class GeminiEmbeddingBatchError(RuntimeError):
    """A batch job cannot safely continue or produce a candidate."""


class GeminiEmbeddingBatchPending(GeminiEmbeddingBatchError):
    def __init__(self, display_name, job_name, status):
        self.display_name = display_name
        self.job_name = job_name
        self.status = status
        super().__init__("Gemini Embedding batch job is not complete.")


class GeminiEmbeddingBatchLock(AbstractContextManager):
    def __init__(self, state_path):
        self.path = Path(f"{state_path}.lock")
        self.descriptor = None

    def __enter__(self):
        if self.path.is_symlink() or (
            callable(getattr(self.path, "is_junction", None))
            and self.path.is_junction()
        ):
            raise GeminiEmbeddingBatchError("Batch lock path cannot be a link.")
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        self.descriptor = os.open(self.path, flags, 0o600)
        try:
            if os.name == "nt":
                import msvcrt

                if os.fstat(self.descriptor).st_size == 0:
                    os.write(self.descriptor, b"\0")
                os.lseek(self.descriptor, 0, os.SEEK_SET)
                msvcrt.locking(self.descriptor, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (ImportError, OSError) as exc:
            os.close(self.descriptor)
            self.descriptor = None
            raise GeminiEmbeddingBatchError(
                "Another process holds the Gemini Embedding batch state lock."
            ) from exc
        return self

    def __exit__(self, exc_type, exc, traceback):
        if self.descriptor is None:
            return
        try:
            if os.name == "nt":
                import msvcrt

                os.lseek(self.descriptor, 0, os.SEEK_SET)
                msvcrt.locking(self.descriptor, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.descriptor, fcntl.LOCK_UN)
        finally:
            os.close(self.descriptor)
            self.descriptor = None


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Batch state contains a duplicate JSON field.")
        result[key] = value
    return result


def _canonical_bytes(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _is_reparse_point(path):
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (callable(is_junction) and is_junction())


def validate_state_path(value):
    path = Path(value)
    if not path.is_absolute() or not path.parent.is_dir():
        raise GeminiEmbeddingBatchError(
            "Batch state path must be absolute and its parent directory must exist."
        )
    if _is_reparse_point(path.parent) or _is_reparse_point(path):
        raise GeminiEmbeddingBatchError("Batch state path cannot contain a link.")
    try:
        parent = path.parent.resolve(strict=True)
        repository = Path(__file__).resolve().parent
        try:
            inside_repository = os.path.commonpath(
                (
                    os.path.normcase(str(repository)),
                    os.path.normcase(str(parent)),
                )
            ) == os.path.normcase(str(repository))
        except ValueError:
            inside_repository = False
        if inside_repository:
            raise GeminiEmbeddingBatchError(
                "Batch state must be stored outside the repository."
            )
    except OSError as exc:
        raise GeminiEmbeddingBatchError("Batch state path is invalid.") from exc
    if path.exists():
        try:
            with open_regular_file(path, binary=True):
                pass
        except (OSError, ValueError) as exc:
            raise GeminiEmbeddingBatchError(
                "Batch state must be a regular, non-linked file."
            ) from exc
    return parent / path.name


def load_batch_state(state_path):
    path = validate_state_path(state_path)
    try:
        with open_regular_file(path, binary=True) as stream:
            raw = stream.read(_MAX_STATE_BYTES + 1)
        if len(raw) > _MAX_STATE_BYTES:
            raise ValueError("Batch state is too large.")
        state = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise GeminiEmbeddingBatchError("Batch state could not be read safely.") from exc
    if not isinstance(state, dict) or set(state) != _STATE_FIELDS:
        raise GeminiEmbeddingBatchError("Batch state fields are invalid.")
    if (
        state.get("schema") != STATE_SCHEMA
        or state.get("status")
        not in {
            "sent_unknown",
            "submitted",
            "job_succeeded",
            "candidate_ready",
            "completed",
            "failed",
        }
        or not isinstance(state.get("display_name"), str)
        or not state["display_name"].startswith("translatorai-embedding-")
        or (
            state.get("job_name") is not None
            and (
                not isinstance(state["job_name"], str)
                or not _JOB_NAME.fullmatch(state["job_name"])
            )
        )
        or (
            state.get("status")
            in {"submitted", "job_succeeded", "candidate_ready", "completed"}
            and state.get("job_name") is None
        )
        or (
            state.get("status") == "sent_unknown"
            and state.get("job_name") is not None
        )
        or state.get("model") != GEMINI_EMBEDDING_MODEL
        or state.get("google_data_tier") != "paid"
        or not all(
            isinstance(state.get(field), str)
            and _SHA256.fullmatch(state[field])
            for field in (
                "request_sha256",
                "source_tm_sha256",
                "source_manifest_sha256",
            )
        )
        or not isinstance(state.get("output_filename"), str)
        or not state["output_filename"]
        or any(
            isinstance(state.get(field), bool)
            or not isinstance(state.get(field), int)
            or state[field] <= 0
            for field in ("item_count", "chapter_count", "pair_count")
        )
        or state["item_count"] != state["pair_count"]
        or not isinstance(state.get("created_at"), str)
        or (
            state.get("output_sha256") is not None
            and (
                not isinstance(state["output_sha256"], str)
                or not _SHA256.fullmatch(state["output_sha256"])
            )
        )
        or (
            state.get("output_dimensionality") is not None
            and not is_valid_gemini_embedding_dimensionality(
                state["output_dimensionality"]
            )
        )
        or (
            state.get("status") in {"candidate_ready", "completed"}
            and state.get("output_sha256") is None
        )
    ):
        raise GeminiEmbeddingBatchError("Batch state values are invalid.")
    return state


def _write_new_state(path, state):
    write_new_child_bytes_atomically(
        str(path.parent),
        path.name,
        _canonical_bytes(state),
    )


def _write_state(path, state):
    write_bytes_atomically(str(path), _canonical_bytes(state))


def _request_sha256(texts, config):
    digest = hashlib.sha256()
    digest.update(
        _canonical_bytes(
            {
                "model": config["model"],
                "protocol": config["protocol"],
                "provider": config["provider"],
                "output_dimensionality": config.get("output_dimensionality"),
                "google_data_tier": config["google_data_tier"],
            }
        )
    )
    for text in texts:
        encoded = _gemini_embedding_content(text, "document")["parts"][0][
            "text"
        ].encode("utf-8")
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
    return digest.hexdigest()


def _create_client(api_key, timeout):
    from google import genai
    from google.genai import types
    from outbound_content_safety import guarded_httpx2_sync_client

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            api_version="v1beta",
            timeout=int(timeout * 1000),
            retry_options=types.HttpRetryOptions(attempts=1),
            httpx_client=guarded_httpx2_sync_client(timeout=timeout),
        ),
    )
    batches = getattr(client, "batches", None)
    if not callable(getattr(batches, "create_embeddings", None)) or not callable(
        getattr(batches, "get", None)
    ):
        close = getattr(client, "close", None)
        if callable(close):
            close()
        raise GeminiEmbeddingBatchError(
            "Installed google-genai does not expose the experimental embedding "
            "batch API; keep using synchronous rebuilds."
        )
    return client


def _job_state(job):
    state = getattr(job, "state", None)
    return getattr(state, "name", state)


def _safe_job_name(job):
    name = getattr(job, "name", None)
    if not isinstance(name, str) or not _JOB_NAME.fullmatch(name):
        return None
    return name


def _find_job_by_display_name(client, display_name):
    batches = getattr(client, "batches", None)
    listing = getattr(batches, "list", None)
    if not callable(listing):
        raise GeminiEmbeddingBatchError(
            "Cannot reconcile an unknown batch submission with this SDK."
        )
    try:
        matches = [
            job
            for job in listing()
            if getattr(job, "display_name", None) == display_name
        ]
    except Exception as exc:
        raise GeminiEmbeddingBatchError(
            "Batch submission status is unknown; inspect the Google batch list "
            "before retrying."
        ) from None
    if len(matches) != 1:
        raise GeminiEmbeddingBatchError(
            "Batch submission status is unknown; no unique matching job was "
            "found. Do not submit again until the Google batch list is checked."
        )
    return _safe_job_name(matches[0])


def _make_state(
    *,
    config,
    display_name,
    request_sha,
    source_tm_sha256,
    source_manifest_sha256,
    output_filename,
    item_count,
    chapter_count,
):
    return {
        "schema": STATE_SCHEMA,
        "status": "sent_unknown",
        "display_name": display_name,
        "job_name": None,
        "model": config["model"],
        "output_dimensionality": config.get("output_dimensionality"),
        "google_data_tier": config["google_data_tier"],
        "request_sha256": request_sha,
        "source_tm_sha256": source_tm_sha256,
        "source_manifest_sha256": source_manifest_sha256,
        "output_filename": output_filename,
        "item_count": item_count,
        "chapter_count": chapter_count,
        "pair_count": item_count,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "output_sha256": None,
    }


def _validate_state_matches(
    state,
    *,
    config,
    request_sha,
    source_tm_sha256,
    source_manifest_sha256,
    output_filename,
    item_count,
    chapter_count,
):
    expected = (
        state["model"] == config["model"]
        and state["output_dimensionality"]
        == config.get("output_dimensionality")
        and state["google_data_tier"] == config["google_data_tier"]
        and state["request_sha256"] == request_sha
        and state["source_tm_sha256"] == source_tm_sha256
        and state["source_manifest_sha256"] == source_manifest_sha256
        and state["output_filename"] == output_filename
        and state["item_count"] == item_count
        and state["chapter_count"] == chapter_count
    )
    if not expected:
        raise GeminiEmbeddingBatchError(
            "Batch state does not match the current source, model, or output."
        )


def _extract_vectors(job, config, expected_count):
    if _job_state(job) != "JOB_STATE_SUCCEEDED":
        raise GeminiEmbeddingBatchError("Gemini Embedding batch did not succeed.")
    destination = getattr(job, "dest", None)
    responses = getattr(destination, "inlined_embed_content_responses", None)
    if not isinstance(responses, list) or len(responses) != expected_count:
        raise GeminiEmbeddingBatchError(
            "Gemini Embedding batch response count did not match its input."
        )
    vectors = []
    for item in responses:
        if getattr(item, "error", None) is not None:
            raise GeminiEmbeddingBatchError(
                "Gemini Embedding batch contains a failed item."
            )
        response = getattr(item, "response", None)
        if _embedding_response_reports_truncation(response):
            raise GeminiEmbeddingBatchError(
                "Gemini Embedding batch reports a truncated input."
            )
        embedding = getattr(response, "embedding", None)
        vector = _validated_vector(getattr(embedding, "values", None))
        if (
            config.get("output_dimensionality") is not None
            and len(vector) != config["output_dimensionality"]
        ):
            raise GeminiEmbeddingBatchError(
                "Gemini Embedding batch returned an unexpected dimension."
            )
        vectors.append(vector)
    if len({len(vector) for vector in vectors}) != 1:
        raise GeminiEmbeddingBatchError(
            "Gemini Embedding batch dimensions were inconsistent."
        )
    identity = embedding_identity_for_vector(vectors[0], config=config)
    if any(
        not is_compatible_embedding(vector, identity, config=config)
        for vector in vectors
    ):
        raise GeminiEmbeddingBatchError(
            "Gemini Embedding batch identity validation failed."
        )
    return vectors, identity


def _raise_for_job(job, state, path):
    status = _job_state(job)
    if status in {
        "JOB_STATE_FAILED",
        "JOB_STATE_CANCELLED",
        "JOB_STATE_EXPIRED",
    }:
        state["status"] = "failed"
        _write_state(path, state)
        raise GeminiEmbeddingBatchError(
            "Gemini Embedding batch failed, was cancelled, or expired; "
            "no candidate was written."
        )
    if status != "JOB_STATE_SUCCEEDED":
        raise GeminiEmbeddingBatchPending(
            state["display_name"],
            state["job_name"],
            status or "unknown",
        )


def generate_embeddings_async_batch(
    texts,
    *,
    state_path,
    output_filename,
    source_tm_sha256,
    source_manifest_sha256,
    item_count,
    chapter_count,
    provider_data_policy,
    api_timeout,
    confirm_send=None,
):
    """Create or resume one explicit paid Gemini Embedding 2 batch job."""
    if not isinstance(texts, list) or not texts or any(
        not isinstance(text, str) or not text.strip() for text in texts
    ):
        raise GeminiEmbeddingBatchError("Gemini batch input is invalid.")
    path = validate_state_path(state_path)
    if item_count != len(texts) or chapter_count <= 0:
        raise GeminiEmbeddingBatchError("Gemini batch counts are invalid.")
    config = validate_embedding_request(
        input_role="document",
        provider_data_policy=provider_data_policy,
        require_api_key=True,
        resolve_api_key=False,
    )
    if (
        config.get("protocol") != "google-genai"
        or config.get("provider", "").lower() != "gemini"
        or config.get("model") != GEMINI_EMBEDDING_MODEL
        or config.get("google_data_tier") != "paid"
    ):
        raise GeminiEmbeddingBatchError(
            "Async batch rebuild requires a paid Gemini Embedding 2 binding."
        )
    request_sha = _request_sha256(texts, config)
    from outbound_content_safety import require_outbound_content_safety

    require_outbound_content_safety(
        {
            "model": config["model"],
            "texts": texts,
            "request_sha256": request_sha,
        },
        operation="embedding_batch_request",
    )
    timeout = parse_api_timeout(api_timeout)

    with GeminiEmbeddingBatchLock(path):
        if path.exists():
            state = load_batch_state(path)
            _validate_state_matches(
                state,
                config=config,
                request_sha=request_sha,
                source_tm_sha256=source_tm_sha256,
                source_manifest_sha256=source_manifest_sha256,
                output_filename=output_filename,
                item_count=item_count,
                chapter_count=chapter_count,
            )
            if state["status"] == "completed":
                raise GeminiEmbeddingBatchError(
                    "Batch candidate is already complete; preserve and use its output."
                )
            if state["status"] == "failed":
                raise GeminiEmbeddingBatchError(
                    "This batch state is terminally failed; use a new state path "
                    "only after reviewing the remote job."
                )
        else:
            ask = confirm_send or input
            if ask(
                "Submit this paid Google Gemini Embedding 2 batch? "
                "Cost is not estimated. Type SEND to continue: "
            ) != "SEND":
                raise GeminiEmbeddingBatchError(
                    "Gemini Embedding batch submission was not confirmed."
                )
            state = None

        api_key = os.environ.get("TRANSLATORAI_EMBEDDING_KEY")
        if not api_key:
            from api_pool_runtime import get_runtime_profile_credential

            api_key = get_runtime_profile_credential("embedding")
        if not api_key and not os.environ.get("TRANSLATORAI_EMBEDDING_CONFIG"):
            api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise GeminiEmbeddingBatchError("Gemini Embedding API key is missing.")
        client = _create_client(api_key, timeout)
        try:
            if state is None:
                from google.genai import types

                contents = [
                    _gemini_embedding_content(text, "document")
                    for text in texts
                ]
                try:
                    validate_gemini_embedding_2_input_tokens(client, contents)
                except RuntimeError as exc:
                    raise GeminiEmbeddingBatchError(str(exc)) from None
                display_name = (
                    f"translatorai-embedding-{uuid.uuid4().hex}"
                )
                state = _make_state(
                    config=config,
                    display_name=display_name,
                    request_sha=request_sha,
                    source_tm_sha256=source_tm_sha256,
                    source_manifest_sha256=source_manifest_sha256,
                    output_filename=output_filename,
                    item_count=item_count,
                    chapter_count=chapter_count,
                )
                _write_new_state(path, state)
                inlined_requests = {"contents": contents}
                inlined_requests.update(_gemini_embed_options(config, types))
                try:
                    job = client.batches.create_embeddings(
                        model=config["model"],
                        src={"inlined_requests": inlined_requests},
                        config={"display_name": display_name},
                    )
                except Exception:
                    raise GeminiEmbeddingBatchError(
                        "Gemini batch submission status is unknown; resume with "
                        "the same state path and do not submit a duplicate."
                    ) from None
                job_name = _safe_job_name(job)
                if job_name is None:
                    raise GeminiEmbeddingBatchError(
                        "Gemini accepted a batch without a usable resource name; "
                        "resume using the stored display name."
                    )
                state["job_name"] = job_name
                state["status"] = "submitted"
                _write_state(path, state)
                raise GeminiEmbeddingBatchPending(
                    display_name,
                    job_name,
                    _job_state(job) or "submitted",
                )

            if state["status"] == "sent_unknown":
                job_name = _find_job_by_display_name(
                    client,
                    state["display_name"],
                )
                if job_name is None:
                    raise GeminiEmbeddingBatchError(
                        "Matching Gemini batch has no resource name; do not resubmit."
                    )
                state["job_name"] = job_name
                state["status"] = "submitted"
                _write_state(path, state)

            job = client.batches.get(name=state["job_name"])
            _raise_for_job(job, state, path)
            try:
                vectors, identity = _extract_vectors(job, config, len(texts))
            except Exception:
                state["status"] = "failed"
                _write_state(path, state)
                raise GeminiEmbeddingBatchError(
                    "Gemini Embedding batch output failed validation."
                ) from None
            if state["status"] != "candidate_ready":
                state["status"] = "job_succeeded"
                _write_state(path, state)
            return vectors, identity
        finally:
            close = getattr(client, "close", None)
            if callable(close):
                close()


def mark_candidate_ready(state_path, output_sha256):
    if not isinstance(output_sha256, str) or not _SHA256.fullmatch(output_sha256):
        raise GeminiEmbeddingBatchError("Candidate output digest is invalid.")
    path = validate_state_path(state_path)
    with GeminiEmbeddingBatchLock(path):
        state = load_batch_state(path)
        if state["status"] == "candidate_ready":
            if state["output_sha256"] != output_sha256:
                raise GeminiEmbeddingBatchError(
                    "Prepared candidate digest does not match the batch state."
                )
            return
        if state["status"] != "job_succeeded":
            raise GeminiEmbeddingBatchError(
                "Batch state is not ready to publish a candidate."
            )
        state["status"] = "candidate_ready"
        state["output_sha256"] = output_sha256
        _write_state(path, state)


def mark_candidate_completed(state_path):
    path = validate_state_path(state_path)
    with GeminiEmbeddingBatchLock(path):
        state = load_batch_state(path)
        if state["status"] == "completed":
            return
        if state["status"] != "candidate_ready":
            raise GeminiEmbeddingBatchError(
                "Batch candidate state was not prepared for publication."
            )
        state["status"] = "completed"
        _write_state(path, state)
