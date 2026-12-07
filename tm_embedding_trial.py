"""Guarded capture of paired rankings from reviewed TM embedding indexes."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import time

from embedding_provider import (
    embedding_identity_for_vector,
    generate_embeddings,
    validate_embedding_request,
)
from tm_embedding_evaluation import _validate_identity, reject_duplicate_json_keys
from tm_review import load_reviewed_tm_snapshot
from utils import (
    open_regular_file,
    parse_api_timeout,
    parse_provider_data_policy,
    write_bytes_atomically,
    write_new_child_bytes_atomically,
)


INPUT_SCHEMA = "translatorai.tm-embedding-ranking-input.v1"
CAPTURE_SCHEMA = "translatorai.tm-embedding-ranking-capture.v2"
MANIFEST_SCHEMA = "translatorai.tm-embedding-ranking-manifest.v2"
CHECKPOINT_SCHEMA = "translatorai.tm-embedding-ranking-checkpoint.v2"
FREEZE_SCHEMA = "translatorai.tm-embedding-ranking-freeze.v2"
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_SHA256 = re.compile(r"[a-f0-9]{64}\Z")
_MAX_INPUT_BYTES = 10 * 1024 * 1024
_MAX_INDEX_BYTES = 256 * 1024 * 1024
_MAX_RECORDS = 100
_MAX_PAIRS = 250_000
_MAX_QUERY_CHARS = 24_000
_MAX_RANKED_RESULTS = 8
_MAX_DEVELOPMENT_FREEZE_AGE_DAYS = 180
_OUTPUT_LOCK_NAME = ".tm-embedding-ranking.lock"


class EmbeddingTrialInputError(ValueError):
    """The local ranking input is malformed or outside the allowed boundary."""


class EmbeddingTrialStateError(RuntimeError):
    """The ranking capture cannot safely continue or resume."""


def _canonical_json(value) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _identifier(value, label: str) -> str:
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise EmbeddingTrialInputError(
            f"{label} must be a short opaque ASCII identifier."
        )
    return value


def _valid_vector(vector, dimensions: int) -> bool:
    if not isinstance(vector, list) or len(vector) != dimensions:
        return False
    for value in vector:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        try:
            if not math.isfinite(value):
                return False
        except (OverflowError, TypeError, ValueError):
            return False
    return True


def _is_reparse_point(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (callable(is_junction) and is_junction())


def _outside_repository(path: Path) -> bool:
    repository_root = Path(__file__).resolve().parent
    candidate = path.resolve(strict=True)
    try:
        return os.path.commonpath(
            (
                os.path.normcase(str(repository_root)),
                os.path.normcase(str(candidate)),
            )
        ) != os.path.normcase(str(repository_root))
    except ValueError:
        return True


def validate_paths(input_path, baseline_path, candidate_path, output_directory):
    query_path = Path(input_path)
    baseline = Path(baseline_path)
    candidate = Path(candidate_path)
    output = Path(output_directory)
    for path, label in (
        (query_path, "query input"),
        (baseline, "baseline index"),
        (candidate, "candidate index"),
    ):
        if _is_reparse_point(path) or not path.is_file():
            raise EmbeddingTrialInputError(
                f"{label} must be a regular, non-linked file."
            )
    if _is_reparse_point(output) or not output.is_dir():
        raise EmbeddingTrialInputError(
            "Output must be an existing, non-linked private directory."
        )
    for path, label in (
        (query_path, "query input"),
        (output, "output directory"),
    ):
        if not _outside_repository(path):
            raise EmbeddingTrialInputError(
                f"{label.capitalize()} must be outside the repository."
            )
    if query_path.stat().st_size > _MAX_INPUT_BYTES:
        raise EmbeddingTrialInputError("Query input exceeds the 10 MiB limit.")
    if (
        baseline.stat().st_size > _MAX_INDEX_BYTES
        or candidate.stat().st_size > _MAX_INDEX_BYTES
    ):
        raise EmbeddingTrialInputError("TM index exceeds the 256 MiB limit.")
    return tuple(
        path.resolve(strict=True)
        for path in (query_path, baseline, candidate, output)
    )


def validate_input(dataset, *, split=None):
    if not isinstance(dataset, dict) or set(dataset) != {
        "schema",
        "experiment",
        "split",
        "records",
    }:
        raise EmbeddingTrialInputError("Input fields do not match the schema.")
    if dataset["schema"] != INPUT_SCHEMA:
        raise EmbeddingTrialInputError("Input schema is unsupported.")
    current_split = dataset["split"]
    if current_split not in {"development", "held_out"} or (
        split is not None and current_split != split
    ):
        raise EmbeddingTrialInputError("Input split does not match the selected action.")
    experiment = dataset["experiment"]
    if not isinstance(experiment, dict) or set(experiment) != {
        "dataset_id",
        "baseline_index_id",
        "candidate_index_id",
    }:
        raise EmbeddingTrialInputError("Experiment fields do not match the schema.")
    normalized_experiment = {
        field: _identifier(experiment[field], field)
        for field in (
            "dataset_id",
            "baseline_index_id",
            "candidate_index_id",
        )
    }
    if (
        normalized_experiment["baseline_index_id"]
        == normalized_experiment["candidate_index_id"]
    ):
        raise EmbeddingTrialInputError("Baseline and candidate index IDs must differ.")
    records = dataset["records"]
    if not isinstance(records, list) or not 1 <= len(records) <= _MAX_RECORDS:
        raise EmbeddingTrialInputError(
            f"Input must contain 1 to {_MAX_RECORDS} queries."
        )
    normalized_records = []
    seen = set()
    for position, record in enumerate(records, start=1):
        if not isinstance(record, dict) or set(record) != {"query_id", "query"}:
            raise EmbeddingTrialInputError(
                f"Query record {position} fields do not match the schema."
            )
        query_id = _identifier(record["query_id"], f"query {position} ID")
        query = record["query"]
        if (
            query_id in seen
            or not isinstance(query, str)
            or not query.strip()
            or len(query) > _MAX_QUERY_CHARS
        ):
            raise EmbeddingTrialInputError(
                f"Query record {position} is duplicated or invalid."
            )
        seen.add(query_id)
        normalized_records.append({"query_id": query_id, "query": query})
    return {
        "experiment": normalized_experiment,
        "split": current_split,
        "records": normalized_records,
    }


def load_input(path, *, split=None):
    source = Path(path)
    try:
        with open_regular_file(source, binary=True) as stream:
            raw = stream.read(_MAX_INPUT_BYTES + 1)
    except (OSError, ValueError) as exc:
        raise EmbeddingTrialInputError("Query input could not be read safely.") from exc
    if len(raw) > _MAX_INPUT_BYTES:
        raise EmbeddingTrialInputError("Query input exceeds the 10 MiB limit.")
    try:
        parsed = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=reject_duplicate_json_keys,
        )
    except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise EmbeddingTrialInputError(
            "Query input must be valid UTF-8 JSON without duplicate fields."
        ) from exc
    return validate_input(parsed, split=split), _sha256(raw)


def _load_reviewed_index(
    path,
    source_root,
    translation_root,
    manifest_relative_path,
    *,
    source_input_root=None,
    source_input_map=None,
):
    source = Path(path)
    with open_regular_file(source, binary=True) as stream:
        raw = stream.read(_MAX_INDEX_BYTES + 1)
    if len(raw) > _MAX_INDEX_BYTES:
        raise EmbeddingTrialInputError("TM index exceeds the 256 MiB limit.")
    try:
        tm = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=reject_duplicate_json_keys,
        )
        reviewed = load_reviewed_tm_snapshot(
            str(source),
            source_root,
            translation_root,
            manifest_relative_path,
            source_input_root=source_input_root,
            source_input_map=source_input_map,
        )
    except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise EmbeddingTrialInputError(
            "TM index is not a valid, current reviewed snapshot."
        ) from exc
    if not isinstance(tm, dict) or not isinstance(reviewed, dict):
        raise EmbeddingTrialInputError("Reviewed TM index is invalid.")
    chapters = reviewed.get("chapters")
    if not isinstance(chapters, dict) or not chapters:
        raise EmbeddingTrialInputError("Reviewed TM index contains no chapters.")

    pairs = []
    identity = None
    chapter_order = list(chapters)
    for chapter in chapter_order:
        chapter_pairs = chapters[chapter]
        if not isinstance(chapter_pairs, list) or not chapter_pairs:
            raise EmbeddingTrialInputError("Reviewed TM chapter is empty.")
        for pair_index, pair in enumerate(chapter_pairs, start=1):
            if not isinstance(pair, dict):
                raise EmbeddingTrialInputError("Reviewed TM pair is invalid.")
            vector = pair.get("embedding")
            pair_identity = pair.get("embedding_identity")
            if (
                not isinstance(pair.get("raw"), str)
                or not pair["raw"].strip()
                or not isinstance(pair.get("translated"), str)
                or not pair["translated"].strip()
            ):
                raise EmbeddingTrialInputError(
                    "Reviewed TM pair or embedding identity is incompatible."
                )
            try:
                _validate_identity(pair_identity, "TM embedding identity")
            except ValueError as exc:
                raise EmbeddingTrialInputError(
                    "TM embedding identity is invalid."
                ) from exc
            if not _valid_vector(vector, pair_identity["dimensions"]):
                raise EmbeddingTrialInputError(
                    "Reviewed TM embedding vector is invalid."
                )
            if identity is None:
                identity = dict(pair_identity)
            if pair_identity != identity:
                raise EmbeddingTrialInputError(
                    "Each index must use one embedding identity."
                )
            pairs.append(
                {
                    "candidate_id": f"tm-{len(pairs) + 1:08d}",
                    "chapter": chapter,
                    "pair_index": pair_index,
                    "raw": pair["raw"],
                    "translated": pair["translated"],
                    "embedding": vector,
                }
            )
            if len(pairs) > _MAX_PAIRS:
                raise EmbeddingTrialInputError(
                    f"TM index exceeds {_MAX_PAIRS} pairs."
                )
    if identity is None:
        raise EmbeddingTrialInputError("Reviewed TM index has no embeddings.")
    try:
        _validate_identity(identity, "TM embedding identity")
    except ValueError as exc:
        raise EmbeddingTrialInputError(
            "TM embedding identity is invalid."
        ) from exc
    return {
        "path": source,
        "sha256": _sha256(raw),
        "identity": identity,
        "chapter_order": chapter_order,
        "pairs": pairs,
        "reviewed": reviewed,
    }


def load_indexes(
    baseline_path,
    candidate_path,
    source_root,
    translation_root,
    manifest_relative_path,
    *,
    source_input_root=None,
    source_input_map=None,
):
    baseline = _load_reviewed_index(
        baseline_path,
        source_root,
        translation_root,
        manifest_relative_path,
        source_input_root=source_input_root,
        source_input_map=source_input_map,
    )
    candidate = _load_reviewed_index(
        candidate_path,
        source_root,
        translation_root,
        manifest_relative_path,
        source_input_root=source_input_root,
        source_input_map=source_input_map,
    )
    if baseline["chapter_order"] != candidate["chapter_order"]:
        raise EmbeddingTrialInputError(
            "Baseline and candidate must contain the same reviewed chapter order."
        )
    if len(baseline["pairs"]) != len(candidate["pairs"]) or any(
        left["candidate_id"] != right["candidate_id"]
        or left["chapter"] != right["chapter"]
        or left["pair_index"] != right["pair_index"]
        or left["raw"] != right["raw"]
        or left["translated"] != right["translated"]
        for left, right in zip(baseline["pairs"], candidate["pairs"])
    ):
        raise EmbeddingTrialInputError(
            "Baseline and candidate must contain the same reviewed raw/translation pairs."
        )
    return baseline, candidate


def _rank(query_vector, index):
    query_norm = math.sqrt(math.fsum(value * value for value in query_vector)) or 1e-9
    scored = []
    for pair in index["pairs"]:
        vector = pair["embedding"]
        vector_norm = math.sqrt(math.fsum(value * value for value in vector)) or 1e-9
        score = math.fsum(
            query_value * pair_value
            for query_value, pair_value in zip(query_vector, vector)
        ) / (query_norm * vector_norm)
        scored.append((score, pair["candidate_id"]))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [candidate_id for _, candidate_id in scored[:_MAX_RANKED_RESULTS]]


def _dataset_key(dataset_id: str) -> str:
    return hashlib.sha256(dataset_id.encode("ascii")).hexdigest()[:20]


def _query_key(dataset_id: str, split: str, query_id: str) -> str:
    return hashlib.sha256(
        f"{dataset_id}\0{split}\0{query_id}".encode("ascii")
    ).hexdigest()[:32]


def _manifest_name(dataset_id: str, split: str) -> str:
    return f".tm-embedding-v2-{_dataset_key(dataset_id)}-{split}.manifest.json"


def _freeze_name(dataset_id: str) -> str:
    return (
        f".tm-embedding-v2-{_dataset_key(dataset_id)}-development-freeze.json"
    )


def _checkpoint_name(dataset_id: str, split: str, query_id: str) -> str:
    return (
        f".tm-embedding-v2-{_dataset_key(dataset_id)}-{split}-"
        f"{_query_key(dataset_id, split, query_id)}.checkpoint.json"
    )


def _intent_name(dataset_id: str, split: str, query_id: str) -> str:
    return _checkpoint_name(dataset_id, split, query_id).replace(
        ".checkpoint.json",
        ".intent.json",
    )


def _load_artifact(path: Path):
    if _is_reparse_point(path) or not path.is_file():
        raise EmbeddingTrialStateError("Capture state artifact is invalid.")
    try:
        with open_regular_file(path, binary=True) as stream:
            return json.loads(
                stream.read().decode("utf-8"),
                object_pairs_hook=reject_duplicate_json_keys,
            )
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise EmbeddingTrialStateError("Capture state artifact is invalid.") from exc


def _write_new_artifact(directory: Path, name: str, payload: dict):
    write_new_child_bytes_atomically(
        str(directory),
        name,
        _canonical_json(payload) + b"\n",
    )


def _write_manifest(trial, input_sha256, baseline, candidate, output):
    experiment = trial["experiment"]
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "experiment": experiment,
        "split": trial["split"],
        "input_sha256": input_sha256,
        "baseline_index_sha256": baseline["sha256"],
        "candidate_index_sha256": candidate["sha256"],
        "baseline_embedding_identity": baseline["identity"],
        "candidate_embedding_identity": candidate["identity"],
        "query_ids": [record["query_id"] for record in trial["records"]],
        "query_sha256s": {
            record["query_id"]: _sha256(_canonical_json(record))
            for record in trial["records"]
        },
    }
    name = _manifest_name(experiment["dataset_id"], trial["split"])
    path = output / name
    if path.exists():
        existing = _load_artifact(path)
        if existing != manifest:
            raise EmbeddingTrialStateError(
                "Capture manifest differs from the original input or indexes."
            )
    else:
        _write_new_artifact(output, name, manifest)
    return manifest


def _validate_checkpoint(checkpoint, manifest, query_id, query_digest):
    if (
        not isinstance(checkpoint, dict)
        or set(checkpoint) != {
            "schema",
            "dataset_id",
            "split",
            "query_id",
            "query_sha256",
            "baseline_index_sha256",
            "candidate_index_sha256",
            "baseline_embedding_identity",
            "candidate_embedding_identity",
            "record",
        }
        or checkpoint.get("schema") != CHECKPOINT_SCHEMA
        or checkpoint.get("dataset_id") != manifest["experiment"]["dataset_id"]
        or checkpoint.get("split") != manifest["split"]
        or checkpoint.get("query_id") != query_id
        or checkpoint.get("query_sha256") != query_digest
        or checkpoint.get("baseline_index_sha256")
        != manifest["baseline_index_sha256"]
        or checkpoint.get("candidate_index_sha256")
        != manifest["candidate_index_sha256"]
        or checkpoint.get("baseline_embedding_identity")
        != manifest["baseline_embedding_identity"]
        or checkpoint.get("candidate_embedding_identity")
        != manifest["candidate_embedding_identity"]
    ):
        raise EmbeddingTrialStateError("Ranking checkpoint does not match its inputs.")
    record = checkpoint["record"]
    if (
        not isinstance(record, dict)
        or set(record) != {
            "split",
            "query_id",
            "status",
            "candidate_ids",
            "baseline_order",
            "candidate_order",
            "baseline_latency_ms",
            "candidate_latency_ms",
            "baseline_embedding_latency_ms",
            "candidate_embedding_latency_ms",
        }
        or record["split"] != manifest["split"]
        or record["query_id"] != query_id
        or not isinstance(record["status"], str)
        or record["status"] not in {"captured", "request_error"}
        or not isinstance(record["candidate_ids"], list)
        or (
            record["status"] == "captured"
            and not 1 <= len(record["candidate_ids"]) <= 16
        )
        or (
            record["status"] == "request_error"
            and (
                record["candidate_ids"]
                or record["baseline_order"]
                or record["candidate_order"]
                or any(
                    record[field] is not None
                    for field in (
                        "baseline_latency_ms",
                        "candidate_latency_ms",
                        "baseline_embedding_latency_ms",
                        "candidate_embedding_latency_ms",
                    )
                )
            )
        )
        or any(
            not isinstance(candidate_id, str)
            or not re.fullmatch(r"tm-[0-9]{8}", candidate_id)
            for candidate_id in record["candidate_ids"]
        )
        or len(set(record["candidate_ids"])) != len(record["candidate_ids"])
    ):
        raise EmbeddingTrialStateError("Ranking checkpoint record is invalid.")
    candidate_ids = set(record["candidate_ids"])
    for field in ("baseline_order", "candidate_order"):
        ranking = record[field]
        if (
            not isinstance(ranking, list)
            or len(ranking) > _MAX_RANKED_RESULTS
            or any(
                not isinstance(candidate_id, str)
                or not re.fullmatch(r"tm-[0-9]{8}", candidate_id)
                for candidate_id in ranking
            )
            or len(set(ranking)) != len(ranking)
            or not set(ranking) <= candidate_ids
        ):
            raise EmbeddingTrialStateError("Ranking checkpoint order is invalid.")
    for field in (
        "baseline_latency_ms",
        "candidate_latency_ms",
        "baseline_embedding_latency_ms",
        "candidate_embedding_latency_ms",
    ):
        value = record[field]
        if record["status"] == "request_error":
            continue
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0
        ):
            raise EmbeddingTrialStateError("Ranking checkpoint timing is invalid.")
    return checkpoint


def _read_checkpoints(trial, manifest, output):
    result = {}
    for source in trial["records"]:
        query_id = source["query_id"]
        path = output / _checkpoint_name(
            trial["experiment"]["dataset_id"],
            trial["split"],
            query_id,
        )
        intent_path = output / _intent_name(
            trial["experiment"]["dataset_id"],
            trial["split"],
            query_id,
        )
        if intent_path.exists():
            if not path.exists():
                source_digest = _sha256(_canonical_json(source))
                intent = _load_artifact(intent_path)
                if (
                    not isinstance(intent, dict)
                    or set(intent) != {
                        "schema",
                        "dataset_id",
                        "split",
                        "query_id",
                        "query_sha256",
                        "baseline_index_sha256",
                        "candidate_index_sha256",
                        "baseline_embedding_identity",
                        "candidate_embedding_identity",
                        "status",
                        "created_at_utc",
                    }
                    or intent.get("schema") != CHECKPOINT_SCHEMA
                    or intent.get("dataset_id")
                    != trial["experiment"]["dataset_id"]
                    or intent.get("split") != trial["split"]
                    or intent.get("query_id") != query_id
                    or intent.get("query_sha256") != source_digest
                    or intent.get("baseline_index_sha256")
                    != manifest["baseline_index_sha256"]
                    or intent.get("candidate_index_sha256")
                    != manifest["candidate_index_sha256"]
                    or intent.get("baseline_embedding_identity")
                    != manifest["baseline_embedding_identity"]
                    or intent.get("candidate_embedding_identity")
                    != manifest["candidate_embedding_identity"]
                    or intent.get("status") != "sent_unknown"
                ):
                    raise EmbeddingTrialStateError(
                        "Unresolved query intent is invalid."
                    )
                raise EmbeddingTrialStateError(
                    "A query has an unknown request state; automatic resend is refused."
                )
            intent = _load_artifact(intent_path)
            source_digest = _sha256(_canonical_json(source))
            if (
                not isinstance(intent, dict)
                or set(intent) != {
                    "schema",
                    "dataset_id",
                    "split",
                    "query_id",
                    "query_sha256",
                    "baseline_index_sha256",
                    "candidate_index_sha256",
                    "baseline_embedding_identity",
                    "candidate_embedding_identity",
                    "status",
                    "created_at_utc",
                }
                or intent.get("schema") != CHECKPOINT_SCHEMA
                or intent.get("dataset_id")
                != trial["experiment"]["dataset_id"]
                or intent.get("split") != trial["split"]
                or intent.get("query_id") != query_id
                or intent.get("query_sha256") != source_digest
                or intent.get("baseline_index_sha256")
                != manifest["baseline_index_sha256"]
                or intent.get("candidate_index_sha256")
                != manifest["candidate_index_sha256"]
                or intent.get("baseline_embedding_identity")
                != manifest["baseline_embedding_identity"]
                or intent.get("candidate_embedding_identity")
                != manifest["candidate_embedding_identity"]
                or intent.get("status") != "sent_unknown"
            ):
                raise EmbeddingTrialStateError(
                    "Checkpoint and unresolved intent do not agree."
                )
        if path.exists():
            query_digest = _sha256(_canonical_json(source))
            result[query_id] = _validate_checkpoint(
                _load_artifact(path),
                manifest,
                query_id,
                query_digest,
            )
            if intent_path.exists():
                intent_path.unlink()
    return result


class EmbeddingTrialLock:
    """An OS-released lock that also works on Windows."""

    def __init__(self, path: Path):
        self.path = path
        self.descriptor = None

    def __enter__(self):
        if _is_reparse_point(self.path):
            raise EmbeddingTrialStateError("Capture lock path cannot be a link.")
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
            raise EmbeddingTrialStateError(
                "Another process holds the ranking capture lock."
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


def summarize_trial(trial, baseline, candidate):
    return {
        "dataset_id": trial["experiment"]["dataset_id"],
        "split": trial["split"],
        "query_count": len(trial["records"]),
        "baseline_index_id": trial["experiment"]["baseline_index_id"],
        "candidate_index_id": trial["experiment"]["candidate_index_id"],
        "baseline_pair_count": len(baseline["pairs"]),
        "candidate_pair_count": len(candidate["pairs"]),
        "baseline_embedding_identity": baseline["identity"],
        "candidate_embedding_identity": candidate["identity"],
    }


def write_candidate_map(trial, baseline, candidate, output_directory):
    if (
        len(baseline["pairs"]) != len(candidate["pairs"])
        or any(
            left["candidate_id"] != right["candidate_id"]
            or left["chapter"] != right["chapter"]
            or left["pair_index"] != right["pair_index"]
            or left["raw"] != right["raw"]
            or left["translated"] != right["translated"]
            for left, right in zip(baseline["pairs"], candidate["pairs"])
        )
    ):
        raise EmbeddingTrialInputError("Reviewed index pair maps do not match.")
    payload = {
        "schema": "translatorai.tm-embedding-candidate-map.v2",
        "dataset_id": trial["experiment"]["dataset_id"],
        "baseline_index_id": trial["experiment"]["baseline_index_id"],
        "candidate_index_id": trial["experiment"]["candidate_index_id"],
        "baseline_index_sha256": baseline["sha256"],
        "candidate_index_sha256": candidate["sha256"],
        "pairs": [
            {
                "candidate_id": pair["candidate_id"],
                "chapter_key": pair["chapter"],
                "pair_index": pair["pair_index"],
            }
            for pair in baseline["pairs"]
        ],
    }
    name = (
        f"tm-embedding-candidate-map-v2-"
        f"{_dataset_key(trial['experiment']['dataset_id'])}.json"
    )
    output = Path(output_directory).resolve(strict=True)
    path = output / name
    if path.exists():
        if _load_artifact(path) != payload:
            raise EmbeddingTrialStateError(
                "Existing candidate map belongs to different indexes."
            )
    else:
        _write_new_artifact(output, name, payload)
    return path


def freeze_development(
    trial,
    input_sha256,
    baseline,
    candidate,
    output_directory,
):
    if trial["split"] != "development":
        raise EmbeddingTrialInputError(
            "Only development capture can be frozen."
        )
    output = Path(output_directory).resolve(strict=True)
    with EmbeddingTrialLock(output / _OUTPUT_LOCK_NAME):
        manifest = _write_manifest(
            trial,
            input_sha256,
            baseline,
            candidate,
            output,
        )
        checkpoints = _read_checkpoints(trial, manifest, output)
        if len(checkpoints) != len(trial["records"]):
            raise EmbeddingTrialStateError(
                "All development queries must be captured before freezing."
            )
        freeze = {
            "schema": FREEZE_SCHEMA,
            "experiment": trial["experiment"],
            "input_sha256": input_sha256,
            "baseline_index_sha256": baseline["sha256"],
            "candidate_index_sha256": candidate["sha256"],
            "baseline_embedding_identity": baseline["identity"],
            "candidate_embedding_identity": candidate["identity"],
            "query_ids": [record["query_id"] for record in trial["records"]],
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        name = _freeze_name(trial["experiment"]["dataset_id"])
        path = output / name
        if path.exists():
            existing = _load_artifact(path)
            stable_fields = set(freeze) - {"created_at_utc"}
            if (
                not isinstance(existing, dict)
                or any(existing.get(field) != freeze[field] for field in stable_fields)
            ):
                raise EmbeddingTrialStateError(
                    "Development is already frozen with different inputs."
                )
        else:
            _write_new_artifact(output, name, freeze)
    return path


def _validate_held_out_freeze(trial, input_sha256, baseline, candidate, output):
    freeze_path = output / _freeze_name(trial["experiment"]["dataset_id"])
    if not freeze_path.is_file():
        raise EmbeddingTrialStateError(
            "Development must be captured and frozen before held-out."
        )
    freeze = _load_artifact(freeze_path)
    if (
        not isinstance(freeze, dict)
        or freeze.get("schema") != FREEZE_SCHEMA
        or freeze.get("experiment") != trial["experiment"]
        or freeze.get("baseline_index_sha256") != baseline["sha256"]
        or freeze.get("candidate_index_sha256") != candidate["sha256"]
        or freeze.get("baseline_embedding_identity") != baseline["identity"]
        or freeze.get("candidate_embedding_identity") != candidate["identity"]
        or trial["split"] != "held_out"
        or not isinstance(freeze.get("query_ids"), list)
    ):
        raise EmbeddingTrialStateError(
            "Held-out indexes or experiment differ from frozen development."
        )
    if set(freeze["query_ids"]) & {
        record["query_id"] for record in trial["records"]
    }:
        raise EmbeddingTrialInputError(
            "Query IDs cannot cross development and held-out."
        )
    created = freeze.get("created_at_utc")
    try:
        frozen_at = datetime.fromisoformat(created)
    except (TypeError, ValueError) as exc:
        raise EmbeddingTrialStateError("Development freeze timestamp is invalid.") from exc
    if (
        frozen_at.tzinfo is None
        or (datetime.now(timezone.utc) - frozen_at).days
        > _MAX_DEVELOPMENT_FREEZE_AGE_DAYS
    ):
        raise EmbeddingTrialStateError(
            "Development freeze is older than the allowed 180 days."
        )
    del input_sha256


def _publish_aggregate(trial, manifest, checkpoints, output):
    del checkpoints
    dataset_id = trial["experiment"]["dataset_id"]
    records = []
    seen_query_ids = set()
    input_sha256s = {}
    for split in ("development", "held_out"):
        manifest_path = output / _manifest_name(dataset_id, split)
        if not manifest_path.exists():
            continue
        split_manifest = _load_artifact(manifest_path)
        if (
            not isinstance(split_manifest, dict)
            or split_manifest.get("schema") != MANIFEST_SCHEMA
            or split_manifest.get("experiment") != trial["experiment"]
            or split_manifest.get("split") != split
            or split_manifest.get("baseline_index_sha256")
            != manifest["baseline_index_sha256"]
            or split_manifest.get("candidate_index_sha256")
            != manifest["candidate_index_sha256"]
            or split_manifest.get("baseline_embedding_identity")
            != manifest["baseline_embedding_identity"]
            or split_manifest.get("candidate_embedding_identity")
            != manifest["candidate_embedding_identity"]
            or not isinstance(split_manifest.get("query_ids"), list)
            or not isinstance(split_manifest.get("query_sha256s"), dict)
            or set(split_manifest["query_ids"])
            != set(split_manifest["query_sha256s"])
        ):
            raise EmbeddingTrialStateError(
                "Ranking manifests do not share the same experiment and indexes."
            )
        input_sha256s[split] = split_manifest["input_sha256"]
        for query_id in split_manifest["query_ids"]:
            if query_id in seen_query_ids:
                raise EmbeddingTrialStateError(
                    "Query IDs cannot cross development and held-out."
                )
            seen_query_ids.add(query_id)
            checkpoint_path = output / _checkpoint_name(
                dataset_id,
                split,
                query_id,
            )
            if not checkpoint_path.exists():
                continue
            checkpoint = _validate_checkpoint(
                _load_artifact(checkpoint_path),
                split_manifest,
                query_id,
                split_manifest["query_sha256s"][query_id],
            )
            records.append(checkpoint["record"])
    capture = {
        "schema": CAPTURE_SCHEMA,
        "experiment": {
            **trial["experiment"],
            "baseline_embedding_identity": manifest[
                "baseline_embedding_identity"
            ],
            "candidate_embedding_identity": manifest[
                "candidate_embedding_identity"
            ],
            "baseline_index_sha256": manifest["baseline_index_sha256"],
            "candidate_index_sha256": manifest["candidate_index_sha256"],
        },
        "input_sha256s": input_sha256s,
        "records": records,
    }
    path = output / (
        f"tm-embedding-rankings-v2-"
        f"{_dataset_key(trial['experiment']['dataset_id'])}.json"
    )
    if path.exists():
        existing = _load_artifact(path)
        if (
            not isinstance(existing, dict)
            or set(existing) != {
                "schema",
                "experiment",
                "input_sha256s",
                "records",
            }
            or existing.get("schema") != CAPTURE_SCHEMA
            or existing.get("experiment") != capture["experiment"]
            or not isinstance(existing.get("input_sha256s"), dict)
            or not set(existing["input_sha256s"]) <= set(input_sha256s)
            or any(
                input_sha256s[split] != digest
                for split, digest in existing["input_sha256s"].items()
            )
            or not isinstance(existing.get("records"), list)
            or len(set(map(_canonical_json, existing["records"])))
            != len(existing["records"])
            or not set(map(_canonical_json, existing["records"]))
            <= set(map(_canonical_json, records))
        ):
            raise EmbeddingTrialStateError(
                "Existing ranking capture is not an unedited prior result."
            )
    write_bytes_atomically(
        str(path),
        _canonical_json(capture) + b"\n",
    )
    return path


def _generate_query_embedding(query, *, api_timeout, provider_data_policy):
    vectors, identity = generate_embeddings(
        [query],
        input_role="query",
        batch_size=1,
        api_timeout=api_timeout,
        provider_data_policy=provider_data_policy,
    )
    if len(vectors) != 1 or identity is None:
        raise EmbeddingTrialStateError(
            "Embedding provider returned an incomplete query vector."
        )
    return vectors[0], identity


def _validate_query_embedding(vector, identity, expected, label):
    try:
        _validate_identity(identity, f"{label} query identity")
    except ValueError as exc:
        raise EmbeddingTrialStateError(
            f"{label.capitalize()} query identity is invalid."
        ) from exc
    if identity != expected or not _valid_vector(vector, expected["dimensions"]):
        raise EmbeddingTrialStateError(
            f"{label.capitalize()} query vector identity does not match "
            "its reviewed index."
        )


def execute_trial(
    trial,
    input_sha256,
    baseline,
    candidate,
    output_directory,
    *,
    embedding_generator=None,
    baseline_embedding_generator=None,
    candidate_embedding_generator=None,
    api_timeout=10.0,
):
    output = Path(output_directory).resolve(strict=True)
    api_timeout = parse_api_timeout(api_timeout)
    provider_data_policy = parse_provider_data_policy(
        os.environ.get("PROVIDER_DATA_POLICY", "{}")
    )
    explicit_pair = (
        baseline_embedding_generator is not None
        or candidate_embedding_generator is not None
    )
    if embedding_generator is not None and explicit_pair:
        raise EmbeddingTrialInputError(
            "Provide either one shared embedding generator or two index generators."
        )
    if explicit_pair and (
        baseline_embedding_generator is None
        or candidate_embedding_generator is None
    ):
        raise EmbeddingTrialInputError(
            "Both baseline and candidate embedding generators are required."
        )
    if embedding_generator is not None:
        if baseline["identity"] != candidate["identity"]:
            raise EmbeddingTrialInputError(
                "Different embedding identities require separate query generators."
            )
        baseline_embedding_generator = embedding_generator
        candidate_embedding_generator = embedding_generator
    elif not explicit_pair:
        if baseline["identity"] != candidate["identity"]:
            raise EmbeddingTrialInputError(
                "Different embedding identities require separate query bindings."
            )
        config = validate_embedding_request(
            input_role="query",
            provider_data_policy=provider_data_policy,
            require_api_key=True,
        )
        try:
            active_identity = embedding_identity_for_vector(
                [0.0] * baseline["identity"]["dimensions"],
                config=config,
            )
        except (KeyError, TypeError, ValueError, RuntimeError) as exc:
            raise EmbeddingTrialInputError(
                "Active embedding configuration is incompatible."
            ) from exc
        if (
            active_identity != baseline["identity"]
            or active_identity != candidate["identity"]
        ):
            raise EmbeddingTrialInputError(
                "Active embedding configuration does not match the reviewed indexes."
            )
        baseline_embedding_generator = _generate_query_embedding
        candidate_embedding_generator = _generate_query_embedding
    with EmbeddingTrialLock(output / _OUTPUT_LOCK_NAME):
        manifest = _write_manifest(
            trial,
            input_sha256,
            baseline,
            candidate,
            output,
        )
        if trial["split"] == "held_out":
            _validate_held_out_freeze(
                trial,
                input_sha256,
                baseline,
                candidate,
                output,
            )
        elif (output / _freeze_name(trial["experiment"]["dataset_id"])).exists():
            raise EmbeddingTrialStateError(
                "Development is frozen and cannot be changed."
            )
        checkpoints = _read_checkpoints(trial, manifest, output)
        pending = []
        for source in trial["records"]:
            query_digest = _sha256(_canonical_json(source))
            if source["query_id"] in checkpoints:
                continue
            pending.append((source, query_digest))
        if not pending:
            return _publish_aggregate(trial, manifest, checkpoints, output)

        for source, query_digest in pending:
            checkpoint_name = _checkpoint_name(
                trial["experiment"]["dataset_id"],
                trial["split"],
                source["query_id"],
            )
            intent_name = _intent_name(
                trial["experiment"]["dataset_id"],
                trial["split"],
                source["query_id"],
            )
            intent = {
                "schema": CHECKPOINT_SCHEMA,
                "dataset_id": trial["experiment"]["dataset_id"],
                "split": trial["split"],
                "query_id": source["query_id"],
                "query_sha256": query_digest,
                "baseline_index_sha256": baseline["sha256"],
                "candidate_index_sha256": candidate["sha256"],
                "baseline_embedding_identity": baseline["identity"],
                "candidate_embedding_identity": candidate["identity"],
                "status": "sent_unknown",
                "created_at_utc": datetime.now(timezone.utc).isoformat(),
            }
            _write_new_artifact(output, intent_name, intent)
            baseline_started = time.perf_counter()
            baseline_query_vector, baseline_query_identity = (
                baseline_embedding_generator(
                    source["query"],
                    api_timeout=api_timeout,
                    provider_data_policy=provider_data_policy,
                )
            )
            baseline_embedding_latency_ms = (
                time.perf_counter() - baseline_started
            ) * 1000
            _validate_query_embedding(
                baseline_query_vector,
                baseline_query_identity,
                baseline["identity"],
                "baseline",
            )
            if baseline_embedding_generator is candidate_embedding_generator:
                candidate_query_vector = baseline_query_vector
                candidate_query_identity = baseline_query_identity
                candidate_embedding_latency_ms = baseline_embedding_latency_ms
            else:
                candidate_started = time.perf_counter()
                candidate_query_vector, candidate_query_identity = (
                    candidate_embedding_generator(
                        source["query"],
                        api_timeout=api_timeout,
                        provider_data_policy=provider_data_policy,
                    )
                )
                candidate_embedding_latency_ms = (
                    time.perf_counter() - candidate_started
                ) * 1000
            _validate_query_embedding(
                candidate_query_vector,
                candidate_query_identity,
                candidate["identity"],
                "candidate",
            )

            baseline_rank_started = time.perf_counter()
            baseline_order = _rank(baseline_query_vector, baseline)
            baseline_latency_ms = (
                baseline_embedding_latency_ms
                + (time.perf_counter() - baseline_rank_started) * 1000
            )
            candidate_rank_started = time.perf_counter()
            candidate_order = _rank(candidate_query_vector, candidate)
            candidate_latency_ms = (
                candidate_embedding_latency_ms
                + (time.perf_counter() - candidate_rank_started) * 1000
            )
            candidate_ids = list(dict.fromkeys(baseline_order + candidate_order))
            record = {
                "split": trial["split"],
                "query_id": source["query_id"],
                "status": "captured",
                "candidate_ids": candidate_ids,
                "baseline_order": baseline_order,
                "candidate_order": candidate_order,
                "baseline_latency_ms": baseline_latency_ms,
                "candidate_latency_ms": candidate_latency_ms,
                "baseline_embedding_latency_ms": baseline_embedding_latency_ms,
                "candidate_embedding_latency_ms": candidate_embedding_latency_ms,
            }
            checkpoint = {
                "schema": CHECKPOINT_SCHEMA,
                "dataset_id": trial["experiment"]["dataset_id"],
                "split": trial["split"],
                "query_id": source["query_id"],
                "query_sha256": query_digest,
                "baseline_index_sha256": baseline["sha256"],
                "candidate_index_sha256": candidate["sha256"],
                "baseline_embedding_identity": baseline["identity"],
                "candidate_embedding_identity": candidate["identity"],
                "record": record,
            }
            _write_new_artifact(output, checkpoint_name, checkpoint)
            (output / intent_name).unlink()
            checkpoints[source["query_id"]] = checkpoint
            _publish_aggregate(trial, manifest, checkpoints, output)
        return _publish_aggregate(trial, manifest, checkpoints, output)


def resolve_unknown_request(
    trial,
    input_sha256,
    baseline,
    candidate,
    output_directory,
    query_id,
    resolution,
):
    if resolution not in {"confirmed_not_sent", "record_as_error"}:
        raise EmbeddingTrialInputError("Unknown request resolution is invalid.")
    query = next(
        (record for record in trial["records"] if record["query_id"] == query_id),
        None,
    )
    if query is None:
        raise EmbeddingTrialInputError("Unknown query ID.")
    output = Path(output_directory).resolve(strict=True)
    with EmbeddingTrialLock(output / _OUTPUT_LOCK_NAME):
        if trial["split"] == "held_out":
            _validate_held_out_freeze(
                trial,
                input_sha256,
                baseline,
                candidate,
                output,
            )
        elif (output / _freeze_name(trial["experiment"]["dataset_id"])).exists():
            raise EmbeddingTrialStateError(
                "Development is frozen and cannot be changed."
            )
        manifest = _write_manifest(
            trial,
            input_sha256,
            baseline,
            candidate,
            output,
        )
        intent_path = output / _intent_name(
            trial["experiment"]["dataset_id"],
            trial["split"],
            query_id,
        )
        checkpoint_path = output / _checkpoint_name(
            trial["experiment"]["dataset_id"],
            trial["split"],
            query_id,
        )
        if not intent_path.exists() or checkpoint_path.exists():
            raise EmbeddingTrialStateError("No unresolved query intent exists.")
        intent = _load_artifact(intent_path)
        expected_digest = _sha256(_canonical_json(query))
        if (
            not isinstance(intent, dict)
            or intent.get("schema") != CHECKPOINT_SCHEMA
            or intent.get("query_sha256") != expected_digest
            or intent.get("baseline_index_sha256") != baseline["sha256"]
            or intent.get("candidate_index_sha256") != candidate["sha256"]
            or intent.get("baseline_embedding_identity")
            != baseline["identity"]
            or intent.get("candidate_embedding_identity")
            != candidate["identity"]
        ):
            raise EmbeddingTrialStateError("Unresolved query intent does not match.")
        if resolution == "confirmed_not_sent":
            intent_path.unlink()
            return "retry_unlocked"
        checkpoint = {
            "schema": CHECKPOINT_SCHEMA,
            "dataset_id": trial["experiment"]["dataset_id"],
            "split": trial["split"],
            "query_id": query_id,
            "query_sha256": expected_digest,
            "baseline_index_sha256": baseline["sha256"],
            "candidate_index_sha256": candidate["sha256"],
            "baseline_embedding_identity": baseline["identity"],
            "candidate_embedding_identity": candidate["identity"],
            "record": {
                "split": trial["split"],
                "query_id": query_id,
                "status": "request_error",
                "candidate_ids": [],
                "baseline_order": [],
                "candidate_order": [],
                "baseline_latency_ms": None,
                "candidate_latency_ms": None,
                "baseline_embedding_latency_ms": None,
                "candidate_embedding_latency_ms": None,
            },
        }
        _write_new_artifact(
            output,
            _checkpoint_name(
                trial["experiment"]["dataset_id"],
                trial["split"],
                query_id,
            ),
            checkpoint,
        )
        intent_path.unlink()
        checkpoints = _read_checkpoints(trial, manifest, output)
        _publish_aggregate(trial, manifest, checkpoints, output)
        return "request_recorded_as_error"
