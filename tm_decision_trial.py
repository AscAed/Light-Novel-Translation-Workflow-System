"""Guarded local capture of human-labeled Gemini Decision trial results."""

from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re

from gemini_decision import (
    DECISION_CHOICE_POLICY_ID,
    DECISION_MODEL,
    DECISION_POLICY_ID,
    DECISION_PROTOCOL,
    DECISION_PROVIDER,
    DECISION_SCORE_POLICY_ID,
    MIN_PROBABILITY_MARGIN,
    MIN_USEFUL_PROBABILITY,
    is_valid_noul_yes_probability,
    noul_confidence_matches_probability,
)
from tm_decision_evaluation import (
    DATASET_SCHEMA_WITH_CACHED_USAGE,
    reject_duplicate_json_keys,
)
from utils import (
    parse_api_timeout,
    parse_provider_data_policy,
    require_provider_data_authorized,
    write_bytes_atomically,
    write_new_child_bytes_atomically,
)


TRIAL_SCHEMA = "translatorai.tm-decision-trial-input.v1"
TRIAL_SCHEMA_V2 = "translatorai.tm-decision-trial-input.v2"
LABEL_REVIEW_RECEIPT_SCHEMA = "translatorai.tm-decision-label-review.v1"
TRIAL_CHECKPOINT_SCHEMA_V3 = "translatorai.tm-decision-trial-checkpoint.v3"
TRIAL_CHECKPOINT_SCHEMA = "translatorai.tm-decision-trial-checkpoint.v4"
TRIAL_MANIFEST_SCHEMA = "translatorai.tm-decision-trial-manifest.v4"
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_CAPTURED_RECORD_FIELDS_V5 = {
    "split",
    "query_id",
    "candidate_ids",
    "cosine_order",
    "decision_order",
    "decision_status",
    "decision_scores",
    "choice_status",
    "choice_order",
    "choice_probabilities",
    "choice_none_probability",
    "choice_confidence",
    "score_status",
    "score_order",
    "score_values",
    "judgments",
    "request_count",
    "latency_ms",
    "provider_input_tokens",
    "reported_cost",
}
_CAPTURED_RECORD_FIELDS = _CAPTURED_RECORD_FIELDS_V5 | {
    "provider_cached_input_tokens",
}
_DECISION_SCORE_FIELDS = {
    "relevance_yes_probability",
    "relevance_confidence",
    "translation_faithful_yes_probability",
    "translation_faithful_confidence",
}
_MAX_INPUT_BYTES = 10 * 1024 * 1024
_MAX_RECORDS = 100
_MAX_CANDIDATES = 8
_MAX_QUERY_CHARS = 24000
_MAX_CANDIDATE_FIELD_CHARS = 2048
_DECISION_CONFIG_ENV = "TRANSLATORAI_DECISION_CONFIG"
_DECISION_KEY_ENV = "TRANSLATORAI_DECISION_KEY"
_PROVIDER_POLICY_ENV = "PROVIDER_DATA_POLICY"
_OUTPUT_LOCK_NAME = ".d1-trial-v5-output.lock"


class TrialInputError(ValueError):
    """The selected trial file is malformed or outside the permitted boundary."""


class TrialStateError(RuntimeError):
    """The trial state cannot safely continue or resume."""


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
        raise TrialInputError(f"{label} must be a short opaque ASCII identifier.")
    return value


def _validate_label_review_receipt(value, *, candidate_count: int) -> dict:
    fields = {
        "schema",
        "reviewer_label",
        "reviewed_at_utc",
        "worksheet_sha256",
        "judgment_count",
    }
    if not isinstance(value, dict) or set(value) != fields:
        raise TrialInputError("Label review receipt fields are invalid.")
    if value["schema"] != LABEL_REVIEW_RECEIPT_SCHEMA:
        raise TrialInputError("Label review receipt schema is unsupported.")
    reviewer_label = _identifier(value["reviewer_label"], "reviewer_label")
    reviewed_at_utc = value["reviewed_at_utc"]
    if not isinstance(reviewed_at_utc, str):
        raise TrialInputError("Label review timestamp must use UTC.")
    try:
        parsed = datetime.fromisoformat(reviewed_at_utc.replace("Z", "+00:00"))
    except ValueError as exc:
        raise TrialInputError("Label review timestamp must use UTC.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise TrialInputError("Label review timestamp must use UTC.")
    worksheet_sha256 = value["worksheet_sha256"]
    if not isinstance(worksheet_sha256, str) or not _SHA256.fullmatch(
        worksheet_sha256
    ):
        raise TrialInputError("Label worksheet digest is invalid.")
    judgment_count = value["judgment_count"]
    if (
        isinstance(judgment_count, bool)
        or not isinstance(judgment_count, int)
        or judgment_count != candidate_count
    ):
        raise TrialInputError("Label review receipt count does not match judgments.")
    return {
        "schema": LABEL_REVIEW_RECEIPT_SCHEMA,
        "reviewer_label": reviewer_label,
        "reviewed_at_utc": reviewed_at_utc,
        "worksheet_sha256": worksheet_sha256,
        "judgment_count": judgment_count,
    }


def _is_reparse_point(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (callable(is_junction) and is_junction())


def _outside_repository(path: Path) -> bool:
    repository_root = Path(__file__).resolve().parent
    candidate = path.resolve(strict=True)
    try:
        return os.path.commonpath(
            (os.path.normcase(str(repository_root)), os.path.normcase(str(candidate)))
        ) != os.path.normcase(str(repository_root))
    except ValueError:
        return True


def validate_trial_paths(input_path, output_directory):
    """Require explicit regular input and an existing private output directory."""
    source = Path(input_path)
    output = Path(output_directory)
    if not _outside_repository(source.parent):
        raise TrialInputError("Trial input must be outside the repository.")
    if _is_reparse_point(source) or not source.is_file():
        raise TrialInputError("Trial input must be a regular, non-linked file.")
    if not _outside_repository(source):
        raise TrialInputError("Trial input must be outside the repository.")
    if _is_reparse_point(output) or not output.is_dir():
        raise TrialInputError(
            "Trial output must be an existing, non-linked private directory."
        )
    if not _outside_repository(output):
        raise TrialInputError("Trial output must be outside the repository.")
    source = source.resolve(strict=True)
    output = output.resolve(strict=True)
    size = source.stat().st_size
    if size > _MAX_INPUT_BYTES:
        raise TrialInputError("Trial input exceeds the 10 MiB size limit.")
    return source, output


def validate_trial_input(dataset, *, split=None):
    """Validate a single human-labeled split without persisting its text."""
    if not isinstance(dataset, dict):
        raise TrialInputError("Trial input fields do not match the supported schema.")
    schema = dataset.get("schema")
    expected_fields = {
        "schema",
        "experiment",
        "split",
        "labels_reviewed",
        "labeling_protocol_id",
        "records",
    }
    if schema == TRIAL_SCHEMA_V2:
        expected_fields.add("label_review_receipt")
    if set(dataset) != expected_fields or schema not in {
        TRIAL_SCHEMA,
        TRIAL_SCHEMA_V2,
    }:
        raise TrialInputError("Trial input schema is unsupported.")
    current_split = dataset["split"]
    if not isinstance(current_split, str) or current_split not in {
        "development",
        "held_out",
    } or (
        split is not None and current_split != split
    ):
        raise TrialInputError("Trial input split does not match the selected action.")
    if dataset["labels_reviewed"] is not True:
        raise TrialInputError("Trial inputs require an explicit human-label attestation.")
    labeling_protocol_id = _identifier(
        dataset["labeling_protocol_id"],
        "labeling_protocol_id",
    )
    experiment = dataset["experiment"]
    if not isinstance(experiment, dict) or set(experiment) != {
        "dataset_id",
        "cosine_index_id",
    }:
        raise TrialInputError("Trial experiment fields do not match the schema.")
    normalized_experiment = {
        field: _identifier(experiment[field], field)
        for field in (
            "dataset_id",
            "cosine_index_id",
        )
    }
    records = dataset["records"]
    if not isinstance(records, list) or not 1 <= len(records) <= _MAX_RECORDS:
        raise TrialInputError(
            f"Trial input must contain 1 to {_MAX_RECORDS} queries."
        )
    normalized_records = []
    seen_queries = set()
    for index, record in enumerate(records, start=1):
        label = f"record {index}"
        if not isinstance(record, dict) or set(record) != {
            "query_id",
            "query",
            "candidate_ids",
            "cosine_order",
            "candidates",
            "judgments",
        }:
            raise TrialInputError(f"{label} fields do not match the schema.")
        query_id = _identifier(record["query_id"], f"{label} query_id")
        if query_id in seen_queries:
            raise TrialInputError("Trial input repeats a query_id.")
        seen_queries.add(query_id)
        query = record["query"]
        if (
            not isinstance(query, str)
            or not query
            or len(query) > _MAX_QUERY_CHARS
        ):
            raise TrialInputError(f"{label} query is empty or exceeds the size limit.")
        candidate_ids = record["candidate_ids"]
        if (
            not isinstance(candidate_ids, list)
            or not 2 <= len(candidate_ids) <= _MAX_CANDIDATES
        ):
            raise TrialInputError(f"{label} must contain 2 to 8 candidates.")
        candidate_ids = [
            _identifier(value, f"{label} candidate_id")
            for value in candidate_ids
        ]
        if len(set(candidate_ids)) != len(candidate_ids):
            raise TrialInputError(f"{label} repeats a candidate_id.")
        cosine_order = record["cosine_order"]
        if (
            not isinstance(cosine_order, list)
            or len(cosine_order) != len(candidate_ids)
        ):
            raise TrialInputError(f"{label} cosine_order must rank every candidate.")
        cosine_order = [
            _identifier(value, f"{label} cosine_order candidate_id")
            for value in cosine_order
        ]
        if set(cosine_order) != set(candidate_ids):
            raise TrialInputError(f"{label} cosine_order must rank every candidate.")
        candidates = record["candidates"]
        if not isinstance(candidates, dict) or set(candidates) != set(candidate_ids):
            raise TrialInputError(f"{label} candidates must match candidate_ids.")
        normalized_candidates = {}
        adapter_candidates = []
        for candidate_id in cosine_order:
            candidate = candidates[candidate_id]
            if not isinstance(candidate, dict) or set(candidate) != {
                "raw",
                "translated",
            }:
                raise TrialInputError(f"{label} candidate fields are invalid.")
            raw = candidate["raw"]
            translated = candidate["translated"]
            if (
                not isinstance(raw, str)
                or not raw
                or len(raw) > _MAX_CANDIDATE_FIELD_CHARS
                or not isinstance(translated, str)
                or not translated
                or len(translated) > _MAX_CANDIDATE_FIELD_CHARS
            ):
                raise TrialInputError(
                    f"{label} candidate text is empty or exceeds the size limit."
                )
            normalized_candidates[candidate_id] = {
                "raw": raw,
                "translated": translated,
            }
            adapter_candidates.append({"raw": raw, "translated": translated})
        shared_input = _canonical_json(
            {
                "query": query,
                "candidates": [
                    {
                        "id": f"candidate_{position}",
                        "raw": normalized_candidates[candidate_id]["raw"],
                        "translated": normalized_candidates[candidate_id][
                            "translated"
                        ],
                    }
                    for position, candidate_id in enumerate(cosine_order)
                ],
            }
        )
        if len(shared_input.decode("utf-8")) > _MAX_QUERY_CHARS:
            raise TrialInputError(f"{label} combined request exceeds the size limit.")
        judgments = record["judgments"]
        if not isinstance(judgments, dict) or set(judgments) != set(candidate_ids):
            raise TrialInputError(f"{label} judgments must match candidate_ids.")
        normalized_judgments = {}
        for candidate_id, judgment in judgments.items():
            if (
                not isinstance(judgment, dict)
                or set(judgment) != {"relevant", "translation_faithful"}
                or type(judgment["relevant"]) is not bool
                or type(judgment["translation_faithful"]) is not bool
            ):
                raise TrialInputError(
                    f"{label} judgments must contain two boolean labels."
                )
            normalized_judgments[candidate_id] = {
                "relevant": judgment["relevant"],
                "translation_faithful": judgment["translation_faithful"],
            }
        normalized_records.append(
            {
                "query_id": query_id,
                "query": query,
                "candidate_ids": candidate_ids,
                "cosine_order": list(cosine_order),
                "candidates": normalized_candidates,
                "adapter_candidates": adapter_candidates,
                "judgments": normalized_judgments,
            }
        )
    normalized = {
        "experiment": normalized_experiment,
        "split": current_split,
        "labels_reviewed": True,
        "labeling_protocol_id": labeling_protocol_id,
        "records": normalized_records,
    }
    if schema == TRIAL_SCHEMA_V2:
        normalized["label_review_receipt"] = _validate_label_review_receipt(
            dataset["label_review_receipt"],
            candidate_count=sum(
                len(record["candidate_ids"]) for record in normalized_records
            ),
        )
    return normalized


def load_trial_input(path, *, split=None):
    source = Path(path)
    raw = source.read_bytes()
    if len(raw) > _MAX_INPUT_BYTES:
        raise TrialInputError("Trial input exceeds the 10 MiB size limit.")
    try:
        parsed = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=reject_duplicate_json_keys,
        )
    except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise TrialInputError("Trial input must be valid UTF-8 JSON.") from exc
    return validate_trial_input(parsed, split=split), _sha256(raw)


def _artifact_id(dataset_id: str) -> str:
    return hashlib.sha256(dataset_id.encode("ascii")).hexdigest()[:20]


def _checkpoint_name(dataset_id: str, split: str, query_id: str) -> str:
    key = f"{dataset_id}\0{split}\0{query_id}".encode("ascii")
    return f".d1-trial-v5-{hashlib.sha256(key).hexdigest()}.checkpoint.json"


def _intent_name(dataset_id: str, split: str, query_id: str) -> str:
    return _checkpoint_name(dataset_id, split, query_id).replace(
        ".checkpoint.json",
        ".intent.json",
    )


def _load_json_artifact(path: Path):
    if _is_reparse_point(path) or not path.is_file():
        raise TrialStateError("Trial state artifact must be a regular file.")
    try:
        return json.loads(
            path.read_bytes().decode("utf-8"),
            object_pairs_hook=reject_duplicate_json_keys,
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise TrialStateError("Trial state artifact is invalid.") from exc


def _validate_captured_record(record, split: str, query_id: str):
    record_fields = set(record) if isinstance(record, dict) else set()
    if (
        not isinstance(record, dict)
        or (
            record_fields != _CAPTURED_RECORD_FIELDS_V5
            and record_fields != _CAPTURED_RECORD_FIELDS
        )
        or record.get("split") != split
        or record.get("query_id") != query_id
    ):
        raise TrialStateError("Trial checkpoint record fields are invalid.")

    candidate_ids = record["candidate_ids"]
    if (
        not isinstance(candidate_ids, list)
        or not 2 <= len(candidate_ids) <= _MAX_CANDIDATES
        or any(
            not isinstance(value, str) or not _IDENTIFIER.fullmatch(value)
            for value in candidate_ids
        )
        or len(set(candidate_ids)) != len(candidate_ids)
    ):
        raise TrialStateError("Trial checkpoint candidate IDs are invalid.")

    cosine_order = record["cosine_order"]
    decision_order = record["decision_order"]
    if (
        not isinstance(cosine_order, list)
        or len(cosine_order) != len(candidate_ids)
        or any(
            not isinstance(value, str) or not _IDENTIFIER.fullmatch(value)
            for value in cosine_order
        )
        or set(cosine_order) != set(candidate_ids)
        or (
            decision_order is not None
            and (
                not isinstance(decision_order, list)
                or len(decision_order) != len(candidate_ids)
                or any(
                    not isinstance(value, str) or not _IDENTIFIER.fullmatch(value)
                    for value in decision_order
                )
                or set(decision_order) != set(candidate_ids)
            )
        )
    ):
        raise TrialStateError("Trial checkpoint ranking is invalid.")

    status = record["decision_status"]
    if not isinstance(status, str) or status not in {
        "promoted",
        "unchanged",
        "uncertain",
        "prompt_blocked",
        "invalid_response",
        "request_error",
    } or (status == "promoted") != (decision_order is not None):
        raise TrialStateError("Trial checkpoint decision status is invalid.")

    judgments = record["judgments"]
    if (
        not isinstance(judgments, dict)
        or set(judgments) != set(candidate_ids)
        or any(
            not isinstance(judgment, dict)
            or set(judgment) != {"relevant", "translation_faithful"}
            or type(judgment["relevant"]) is not bool
            or type(judgment["translation_faithful"]) is not bool
            for judgment in judgments.values()
        )
    ):
        raise TrialStateError("Trial checkpoint human labels are invalid.")

    scores = record["decision_scores"]
    if scores is not None:
        if not isinstance(scores, dict) or set(scores) != set(candidate_ids):
            raise TrialStateError("Trial checkpoint decision scores are invalid.")
        for score in scores.values():
            if (
                not isinstance(score, dict)
                or set(score) != _DECISION_SCORE_FIELDS
                or any(
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)
                    or not 0 <= value <= 1
                    for value in score.values()
                )
                or not is_valid_noul_yes_probability(
                    score["relevance_yes_probability"]
                )
                or not is_valid_noul_yes_probability(
                    score["translation_faithful_yes_probability"]
                )
            ):
                raise TrialStateError("Trial checkpoint decision scores are invalid.")
            if not (
                noul_confidence_matches_probability(
                    score["relevance_yes_probability"],
                    score["relevance_confidence"],
                )
                and noul_confidence_matches_probability(
                    score["translation_faithful_yes_probability"],
                    score["translation_faithful_confidence"],
                )
            ):
                raise TrialStateError("Trial checkpoint Decision confidence is inconsistent.")

    choice_status = record["choice_status"]
    choice_order = record["choice_order"]
    choice_probabilities = record["choice_probabilities"]
    choice_none_probability = record["choice_none_probability"]
    choice_confidence = record["choice_confidence"]
    if not isinstance(choice_status, str) or choice_status not in {
        "promoted",
        "unchanged",
        "uncertain",
        "no_usable_candidate",
        "prompt_blocked",
        "invalid_response",
        "request_error",
    }:
        raise TrialStateError("Trial checkpoint choice status is invalid.")
    if choice_status == "promoted" and (
        not isinstance(choice_order, list)
        or len(choice_order) != len(candidate_ids)
        or any(
            not isinstance(value, str) or not _IDENTIFIER.fullmatch(value)
            for value in choice_order
        )
        or set(choice_order) != set(candidate_ids)
    ):
        raise TrialStateError("Trial checkpoint choice ranking is invalid.")
    if (
        choice_status == "no_usable_candidate"
        and choice_order != []
    ) or (
        choice_status
        not in {"promoted", "no_usable_candidate"}
        and choice_order is not None
    ):
        raise TrialStateError("Trial checkpoint choice ranking is invalid.")
    if choice_order is not None and (
        not isinstance(choice_order, list)
        or any(
            not isinstance(value, str) or not _IDENTIFIER.fullmatch(value)
            for value in choice_order
        )
        or len(set(choice_order)) != len(choice_order)
        or not set(choice_order) <= set(candidate_ids)
    ):
        raise TrialStateError("Trial checkpoint choice ranking is invalid.")
    if choice_probabilities is not None:
        if (
            not isinstance(choice_probabilities, dict)
            or set(choice_probabilities) != set(candidate_ids)
            or any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not 0 <= value <= 1
                for value in choice_probabilities.values()
            )
            or isinstance(choice_none_probability, bool)
            or not isinstance(choice_none_probability, (int, float))
            or not math.isfinite(choice_none_probability)
            or not 0 <= choice_none_probability <= 1
            or abs(
                math.fsum(choice_probabilities.values())
                + choice_none_probability
                - 1.0
            )
            > 0.01
        ):
            raise TrialStateError("Trial checkpoint choice probabilities are invalid.")
    elif choice_none_probability is not None:
        raise TrialStateError("Trial checkpoint choice probabilities are invalid.")
    if choice_confidence is not None and (
        isinstance(choice_confidence, bool)
        or not isinstance(choice_confidence, (int, float))
        or not math.isfinite(choice_confidence)
        or not 0 <= choice_confidence <= 1
    ):
        raise TrialStateError("Trial checkpoint choice confidence is invalid.")
    choice_has_response = choice_status in {
        "promoted",
        "unchanged",
        "uncertain",
        "no_usable_candidate",
    }
    choice_has_evidence = (
        choice_probabilities is not None
        and choice_none_probability is not None
        and choice_confidence is not None
    )
    if choice_has_response != choice_has_evidence:
        raise TrialStateError("Trial checkpoint choice evidence is incomplete.")
    if choice_has_response and abs(
        choice_confidence
        - max(
            [
                *choice_probabilities.values(),
                choice_none_probability,
            ]
        )
    ) > 0.01:
        raise TrialStateError("Trial checkpoint choice confidence is inconsistent.")

    score_status = record["score_status"]
    score_order = record["score_order"]
    score_values = record["score_values"]
    if score_status not in {
        "not_requested",
        "valid",
        "prompt_blocked",
        "invalid_response",
        "request_error",
    }:
        raise TrialStateError("Trial checkpoint score status is invalid.")
    if score_status == "valid":
        if (
            not isinstance(score_values, dict)
            or set(score_values) != set(candidate_ids)
            or not isinstance(score_order, list)
            or len(score_order) != len(candidate_ids)
            or set(score_order) != set(candidate_ids)
        ):
            raise TrialStateError("Trial checkpoint score evidence is invalid.")
        for value in score_values.values():
            if (
                not isinstance(value, dict)
                or set(value) != {"score", "probabilities", "confidence"}
            ):
                raise TrialStateError("Trial checkpoint score evidence is invalid.")
            score = value["score"]
            probabilities = value["probabilities"]
            confidence = value["confidence"]
            if (
                isinstance(score, bool)
                or not isinstance(score, (int, float))
                or not math.isfinite(score)
                or not 0 <= score <= 4
                or not isinstance(probabilities, list)
                or len(probabilities) != 5
                or any(
                    isinstance(probability, bool)
                    or not isinstance(probability, (int, float))
                    or not math.isfinite(probability)
                    or not 0 <= probability <= 1
                    for probability in probabilities
                )
                or abs(math.fsum(probabilities) - 1.0) > 0.01
                or abs(
                    score
                    - math.fsum(
                        index * probability
                        for index, probability in enumerate(probabilities)
                    )
                )
                > 0.01
                or isinstance(confidence, bool)
                or not isinstance(confidence, (int, float))
                or not math.isfinite(confidence)
                or not 0 <= confidence <= 1
            ):
                raise TrialStateError("Trial checkpoint score evidence is invalid.")
        expected_score_order = sorted(
            candidate_ids,
            key=lambda candidate_id: (
                -score_values[candidate_id]["score"],
                candidate_ids.index(candidate_id),
            ),
        )
        if score_order != expected_score_order:
            raise TrialStateError("Trial checkpoint score ranking is invalid.")
    elif score_order is not None or score_values is not None:
        raise TrialStateError("Trial checkpoint score evidence is inconsistent.")

    if (
        isinstance(record["request_count"], bool)
        or not isinstance(record["request_count"], int)
        or record["request_count"] != 1
        or score_status == "not_requested"
        or record["reported_cost"] is not None
    ):
        raise TrialStateError("Trial checkpoint request metadata is invalid.")
    latency_ms = record["latency_ms"]
    if latency_ms is not None and (
        isinstance(latency_ms, bool)
        or not isinstance(latency_ms, (int, float))
        or not math.isfinite(latency_ms)
        or latency_ms < 0
    ):
        raise TrialStateError("Trial checkpoint latency is invalid.")
    input_tokens = record["provider_input_tokens"]
    if input_tokens is not None and (
        isinstance(input_tokens, bool)
        or not isinstance(input_tokens, int)
        or not 0 <= input_tokens <= 2**63 - 1
    ):
        raise TrialStateError("Trial checkpoint token metadata is invalid.")
    cached_input_tokens = record.get("provider_cached_input_tokens")
    if cached_input_tokens is not None and (
        isinstance(cached_input_tokens, bool)
        or not isinstance(cached_input_tokens, int)
        or not 0 <= cached_input_tokens <= 2**63 - 1
        or (
            input_tokens is not None
            and cached_input_tokens > input_tokens
        )
    ):
        raise TrialStateError(
            "Trial checkpoint cached-token metadata is invalid."
        )


def _write_new_artifact(output_directory: Path, name: str, payload: dict):
    write_new_child_bytes_atomically(
        str(output_directory),
        name,
        _canonical_json(payload) + b"\n",
    )


class TrialRunLock:
    """An OS-released lock that also works on Windows."""

    def __init__(self, path: Path):
        self.path = path
        self.descriptor = None

    def __enter__(self):
        if _is_reparse_point(self.path):
            raise TrialStateError("Trial lock path cannot be a link.")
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
            raise TrialStateError("Another trial process holds the dataset lock.") from exc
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


def _input_experiment(trial: dict) -> dict:
    return dict(trial["experiment"])


def _output_experiment(trial: dict) -> dict:
    return {
        **_input_experiment(trial),
        "decision_model_id": DECISION_MODEL,
        "decision_policy_id": DECISION_POLICY_ID,
        "choice_policy_id": DECISION_CHOICE_POLICY_ID,
        "score_policy_id": DECISION_SCORE_POLICY_ID,
        "minimum_useful_score": MIN_USEFUL_PROBABILITY,
        "minimum_score_margin": MIN_PROBABILITY_MARGIN,
    }


def _checkpoint_records(output_directory: Path, dataset_id: str) -> dict:
    prefix = ".d1-trial-v5-"
    checkpoints = {}
    for path in output_directory.glob(f"{prefix}*.checkpoint.json"):
        checkpoint = _load_json_artifact(path)
        if not isinstance(checkpoint, dict) or set(checkpoint) != {
            "schema",
            "dataset_id",
            "split",
            "query_id",
            "input_sha256",
            "record",
        }:
            raise TrialStateError("Trial checkpoint fields are invalid.")
        expected_record_fields = (
            _CAPTURED_RECORD_FIELDS_V5
            if checkpoint.get("schema") == TRIAL_CHECKPOINT_SCHEMA_V3
            else _CAPTURED_RECORD_FIELDS
        )
        if (
            checkpoint["schema"]
            not in {TRIAL_CHECKPOINT_SCHEMA_V3, TRIAL_CHECKPOINT_SCHEMA}
            or checkpoint["dataset_id"] != dataset_id
            or not isinstance(checkpoint["split"], str)
            or checkpoint["split"] not in {"development", "held_out"}
            or not isinstance(checkpoint["query_id"], str)
            or not _IDENTIFIER.fullmatch(checkpoint["query_id"])
            or not isinstance(checkpoint["input_sha256"], str)
            or not _SHA256.fullmatch(checkpoint["input_sha256"])
            or path.name
            != _checkpoint_name(
                dataset_id,
                checkpoint["split"],
                checkpoint["query_id"],
            )
            or not isinstance(checkpoint["record"], dict)
            or set(checkpoint["record"]) != expected_record_fields
            or checkpoint["record"].get("split") != checkpoint["split"]
            or checkpoint["record"].get("query_id") != checkpoint["query_id"]
        ):
            raise TrialStateError("Trial checkpoint identity is invalid.")
        _validate_captured_record(
            checkpoint["record"],
            checkpoint["split"],
            checkpoint["query_id"],
        )
        key = (checkpoint["split"], checkpoint["query_id"])
        if key in checkpoints:
            raise TrialStateError("Trial contains duplicate checkpoint identities.")
        checkpoints[key] = checkpoint
    return checkpoints


def _load_intents(output_directory: Path, dataset_id: str) -> dict:
    intents = {}
    for path in output_directory.glob(".d1-trial-v5-*.intent.json"):
        intent = _load_json_artifact(path)
        if not isinstance(intent, dict) or set(intent) != {
            "schema",
            "dataset_id",
            "split",
            "query_id",
            "input_sha256",
            "status",
            "created_at_utc",
        }:
            raise TrialStateError("Trial request intent fields are invalid.")
        if (
            intent["schema"]
            not in {TRIAL_CHECKPOINT_SCHEMA_V3, TRIAL_CHECKPOINT_SCHEMA}
            or intent["dataset_id"] != dataset_id
            or not isinstance(intent["split"], str)
            or intent["split"] not in {"development", "held_out"}
            or not isinstance(intent["query_id"], str)
            or not _IDENTIFIER.fullmatch(intent["query_id"])
            or not isinstance(intent["input_sha256"], str)
            or not _SHA256.fullmatch(intent["input_sha256"])
            or intent["status"] != "sent_unknown"
            or not isinstance(intent["created_at_utc"], str)
            or path.name
            != _intent_name(dataset_id, intent["split"], intent["query_id"])
        ):
            raise TrialStateError("Trial request intent identity is invalid.")
        key = (intent["split"], intent["query_id"])
        if key in intents:
            raise TrialStateError("Trial contains duplicate request intents.")
        intents[key] = (path, intent)
    return intents


def _development_digest(checkpoints: dict, dataset_id: str) -> str:
    development = [
        checkpoint
        for (split, _), checkpoint in checkpoints.items()
        if split == "development"
    ]
    if not development:
        raise TrialStateError("Development trial results are missing.")
    development.sort(key=lambda item: item["query_id"])
    return _sha256(_canonical_json(development))


def _validate_existing_dataset(
    target: Path,
    trial: dict,
    checkpoints: dict,
):
    if not target.exists():
        return
    existing = _load_json_artifact(target)
    if (
        not isinstance(existing, dict)
        or set(existing) != {"schema", "experiment", "records"}
        or existing.get("schema") != DATASET_SCHEMA_WITH_CACHED_USAGE
        or existing.get("experiment") != _output_experiment(trial)
        or not isinstance(existing.get("records"), list)
        or not existing["records"]
    ):
        raise TrialStateError(
            "Existing trial result is not owned by this capture run."
        )
    seen = set()
    for record in existing["records"]:
        if not isinstance(record, dict):
            raise TrialStateError("Existing trial result records are invalid.")
        split = record.get("split")
        query_id = record.get("query_id")
        if (
            not isinstance(split, str)
            or split not in {"development", "held_out"}
            or not isinstance(query_id, str)
            or not _IDENTIFIER.fullmatch(query_id)
        ):
            raise TrialStateError("Existing trial result identity is invalid.")
        if set(record) != _CAPTURED_RECORD_FIELDS:
            raise TrialStateError("Existing trial result records are invalid.")
        _validate_captured_record(record, split, query_id)
        key = (split, query_id)
        checkpoint = checkpoints.get(key)
        if (
            key in seen
            or checkpoint is None
            or _captured_record_with_cached_usage(checkpoint["record"]) != record
        ):
            raise TrialStateError(
                "Existing trial result does not match its checkpoints."
            )
        seen.add(key)


def _write_dataset(output_directory: Path, trial: dict, checkpoints: dict) -> Path:
    records = [
        _captured_record_with_cached_usage(checkpoint["record"])
        for (_, _), checkpoint in sorted(checkpoints.items())
    ]
    dataset = {
        "schema": DATASET_SCHEMA_WITH_CACHED_USAGE,
        "experiment": _output_experiment(trial),
        "records": records,
    }
    if {record["split"] for record in records} == {"development", "held_out"}:
        from tm_decision_evaluation import validate_dataset

        validate_dataset(dataset)
    target = output_directory / "tm-decision-gold-v6.json"
    if _is_reparse_point(target):
        raise TrialStateError("Trial dataset output cannot be a link.")
    _validate_existing_dataset(target, trial, checkpoints)
    serialized = _canonical_json(dataset) + b"\n"
    if target.exists():
        write_bytes_atomically(str(target), serialized)
    else:
        write_new_child_bytes_atomically(
            str(output_directory),
            target.name,
            serialized,
        )
    return target


def _captured_record_with_cached_usage(record: dict) -> dict:
    normalized = dict(record)
    normalized.setdefault("provider_cached_input_tokens", None)
    return normalized


def _validate_held_out_freeze(
    trial: dict,
    input_sha256: str,
    output_directory: Path,
    checkpoints: dict,
) -> Path:
    dataset_id = trial["experiment"]["dataset_id"]
    stem = f".d1-trial-v5-{_artifact_id(dataset_id)}"
    development_marker_path = output_directory / f"{stem}.development-freeze.json"
    if not development_marker_path.is_file():
        raise TrialStateError("Development must be frozen before held-out execution.")
    development_marker = _load_json_artifact(development_marker_path)
    expected_marker_fields = {
        "schema",
        "dataset_id",
        "experiment",
        "labeling_protocol_id",
        "input_sha256",
        "development_results_sha256",
    }
    expected_development_digest = _development_digest(checkpoints, dataset_id)
    if (
        not isinstance(development_marker, dict)
        or set(development_marker) != expected_marker_fields
        or development_marker.get("schema")
        != "translatorai.tm-decision-development-freeze.v3"
        or development_marker.get("dataset_id") != dataset_id
        or development_marker.get("experiment") != _input_experiment(trial)
        or development_marker.get("labeling_protocol_id")
        != trial["labeling_protocol_id"]
        or not isinstance(development_marker.get("input_sha256"), str)
        or not _SHA256.fullmatch(development_marker["input_sha256"])
        or not isinstance(
            development_marker.get("development_results_sha256"),
            str,
        )
        or not _SHA256.fullmatch(
            development_marker["development_results_sha256"]
        )
        or development_marker.get("development_results_sha256")
        != expected_development_digest
    ):
        raise TrialStateError("Frozen development identity has changed.")
    held_out_marker = {
        "schema": "translatorai.tm-decision-held-out-freeze.v3",
        "dataset_id": dataset_id,
        "experiment": _input_experiment(trial),
        "labeling_protocol_id": trial["labeling_protocol_id"],
        "input_sha256": input_sha256,
        "development_results_sha256": expected_development_digest,
    }
    marker_name = f"{stem}.held-out-freeze.json"
    marker_path = output_directory / marker_name
    if marker_path.exists():
        if _load_json_artifact(marker_path) != held_out_marker:
            raise TrialStateError(
                "Held-out input differs from the sealed confirmation set."
            )
    else:
        _write_new_artifact(output_directory, marker_name, held_out_marker)
    return marker_path


def _record_from_observation(trial: dict, source: dict, observation: dict) -> dict:
    if not isinstance(observation, dict):
        raise TrialStateError("Decision observation is invalid.")
    candidate_ids = source["cosine_order"]
    scores = observation.get("candidate_scores")
    if scores is None:
        normalized_scores = None
    else:
        if not isinstance(scores, list) or len(scores) != len(candidate_ids):
            raise TrialStateError("Decision observation score count is invalid.")
        required_score_fields = {
            "relevance_yes_probability",
            "relevance_confidence",
            "translation_faithful_yes_probability",
            "translation_faithful_confidence",
        }
        for score in scores:
            if (
                not isinstance(score, dict)
                or set(score) != required_score_fields
                or any(
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)
                    or not 0 <= value <= 1
                    for value in score.values()
                )
                or not is_valid_noul_yes_probability(
                    score["relevance_yes_probability"]
                )
                or not is_valid_noul_yes_probability(
                    score["translation_faithful_yes_probability"]
                )
            ):
                raise TrialStateError("Decision observation scores are invalid.")
            if not (
                noul_confidence_matches_probability(
                    score["relevance_yes_probability"],
                    score["relevance_confidence"],
                )
                and noul_confidence_matches_probability(
                    score["translation_faithful_yes_probability"],
                    score["translation_faithful_confidence"],
                )
            ):
                raise TrialStateError("Decision observation confidence is inconsistent.")
        normalized_scores = {
            candidate_id: score
            for candidate_id, score in zip(candidate_ids, scores)
        }
    decision_order = observation.get("decision_order")
    if decision_order is None:
        normalized_order = None
    else:
        if (
            not isinstance(decision_order, list)
            or len(decision_order) != len(candidate_ids)
            or any(
                isinstance(index, bool)
                or not isinstance(index, int)
                or not 0 <= index < len(candidate_ids)
                for index in decision_order
            )
            or set(decision_order) != set(range(len(candidate_ids)))
        ):
            raise TrialStateError("Decision observation order is invalid.")
        normalized_order = [candidate_ids[index] for index in decision_order]
    status = observation.get("decision_status")
    if status not in {
        "promoted",
        "unchanged",
        "uncertain",
        "prompt_blocked",
        "invalid_response",
        "request_error",
    }:
        raise TrialStateError("Decision observation status is invalid.")
    choice = observation.get("choice_experiment")
    if not isinstance(choice, dict) or set(choice) != {
        "status",
        "order",
        "probabilities",
        "none_probability",
        "confidence",
    }:
        raise TrialStateError("Decision choice observation is invalid.")
    choice_status = choice.get("status")
    if choice_status not in {
        "promoted",
        "unchanged",
        "uncertain",
        "no_usable_candidate",
        "prompt_blocked",
        "invalid_response",
        "request_error",
    }:
        raise TrialStateError("Decision choice observation status is invalid.")
    choice_order = choice.get("order")
    if choice_status == "promoted" and (
        not isinstance(choice_order, list)
        or len(choice_order) != len(candidate_ids)
        or any(
            isinstance(index, bool)
            or not isinstance(index, int)
            or not 0 <= index < len(candidate_ids)
            for index in choice_order
        )
        or set(choice_order) != set(range(len(candidate_ids)))
    ):
        raise TrialStateError("Decision choice observation order is invalid.")
    if (
        choice_status == "no_usable_candidate"
        and choice_order != []
    ) or (
        choice_status
        not in {"promoted", "no_usable_candidate"}
        and choice_order is not None
    ):
        raise TrialStateError("Decision choice observation order is invalid.")
    if choice_order is not None and (
        not isinstance(choice_order, list)
        or any(
            isinstance(index, bool)
            or not isinstance(index, int)
            or not 0 <= index < len(candidate_ids)
            for index in choice_order
        )
        or len(set(choice_order)) != len(choice_order)
    ):
        raise TrialStateError("Decision choice observation order is invalid.")
    normalized_choice_order = (
        None
        if choice_order is None
        else [candidate_ids[index] for index in choice_order]
    )
    probabilities = choice.get("probabilities")
    choice_none_probability = choice.get("none_probability")
    if probabilities is None:
        normalized_choice_probabilities = None
        if choice_none_probability is not None:
            raise TrialStateError(
                "Decision choice observation probabilities are invalid."
            )
    else:
        if (
            not isinstance(probabilities, list)
            or len(probabilities) != len(candidate_ids)
            or any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not 0 <= value <= 1
                for value in probabilities
            )
        ):
            raise TrialStateError(
                "Decision choice observation probabilities are invalid."
            )
        if (
            isinstance(choice_none_probability, bool)
            or not isinstance(choice_none_probability, (int, float))
            or not math.isfinite(choice_none_probability)
            or not 0 <= choice_none_probability <= 1
            or abs(
                math.fsum(probabilities)
                + choice_none_probability
                - 1.0
            )
            > 0.01
        ):
            raise TrialStateError(
                "Decision choice observation probabilities are invalid."
            )
        normalized_choice_probabilities = {
            candidate_id: probability
            for candidate_id, probability in zip(candidate_ids, probabilities)
        }
    choice_confidence = choice.get("confidence")
    if choice_confidence is not None and (
        isinstance(choice_confidence, bool)
        or not isinstance(choice_confidence, (int, float))
        or not math.isfinite(choice_confidence)
        or not 0 <= choice_confidence <= 1
    ):
        raise TrialStateError("Decision choice observation confidence is invalid.")
    choice_has_response = choice_status in {
        "promoted",
        "unchanged",
        "uncertain",
        "no_usable_candidate",
    }
    choice_has_evidence = (
        normalized_choice_probabilities is not None
        and choice_none_probability is not None
        and choice_confidence is not None
    )
    if choice_has_response != choice_has_evidence:
        raise TrialStateError("Decision choice observation evidence is incomplete.")
    if choice_has_response and abs(
        choice_confidence
        - max(
            [
                *normalized_choice_probabilities.values(),
                choice_none_probability,
            ]
        )
    ) > 0.01:
        raise TrialStateError("Decision choice observation confidence is inconsistent.")
    score_experiment = observation.get("score_experiment")
    if not isinstance(score_experiment, dict) or set(score_experiment) != {
        "status",
        "order",
        "scores",
    }:
        raise TrialStateError("Decision score observation is invalid.")
    score_status = score_experiment["status"]
    if score_status not in {
        "valid",
        "prompt_blocked",
        "invalid_response",
        "request_error",
    }:
        raise TrialStateError("Decision score observation status is invalid.")
    score_order = score_experiment["order"]
    score_values = score_experiment["scores"]
    if score_status == "valid":
        if (
            not isinstance(score_order, list)
            or len(score_order) != len(candidate_ids)
            or any(
                isinstance(index, bool)
                or not isinstance(index, int)
                or not 0 <= index < len(candidate_ids)
                for index in score_order
            )
            or set(score_order) != set(range(len(candidate_ids)))
            or not isinstance(score_values, list)
            or len(score_values) != len(candidate_ids)
        ):
            raise TrialStateError("Decision score observation order is invalid.")
        normalized_score_values = {}
        for candidate_id, value in zip(candidate_ids, score_values):
            if (
                not isinstance(value, dict)
                or set(value) != {"score", "probabilities", "confidence"}
            ):
                raise TrialStateError("Decision score observation is invalid.")
            score = value["score"]
            probabilities = value["probabilities"]
            confidence = value["confidence"]
            if (
                isinstance(score, bool)
                or not isinstance(score, (int, float))
                or not math.isfinite(score)
                or not 0 <= score <= 4
                or not isinstance(probabilities, list)
                or len(probabilities) != 5
                or any(
                    isinstance(probability, bool)
                    or not isinstance(probability, (int, float))
                    or not math.isfinite(probability)
                    or not 0 <= probability <= 1
                    for probability in probabilities
                )
                or abs(math.fsum(probabilities) - 1.0) > 0.01
                or abs(
                    score
                    - math.fsum(
                        index * probability
                        for index, probability in enumerate(probabilities)
                    )
                )
                > 0.01
                or isinstance(confidence, bool)
                or not isinstance(confidence, (int, float))
                or not math.isfinite(confidence)
                or not 0 <= confidence <= 1
            ):
                raise TrialStateError("Decision score observation is invalid.")
            normalized_score_values[candidate_id] = value
        normalized_score_order = [candidate_ids[index] for index in score_order]
        expected_score_order = sorted(
            candidate_ids,
            key=lambda candidate_id: (
                -normalized_score_values[candidate_id]["score"],
                candidate_ids.index(candidate_id),
            ),
        )
        if normalized_score_order != expected_score_order:
            raise TrialStateError("Decision score observation order is invalid.")
    elif score_order is None and score_values is None:
        normalized_score_order = None
        normalized_score_values = None
    else:
        raise TrialStateError("Decision score observation is inconsistent.")
    latency_ms = observation.get("latency_ms")
    if latency_ms is not None and (
        isinstance(latency_ms, bool)
        or not isinstance(latency_ms, (int, float))
        or not math.isfinite(latency_ms)
        or latency_ms < 0
    ):
        raise TrialStateError("Decision observation latency is invalid.")
    input_tokens = observation.get("provider_input_tokens")
    if input_tokens is not None and (
        isinstance(input_tokens, bool)
        or not isinstance(input_tokens, int)
        or not 0 <= input_tokens <= 2**63 - 1
    ):
        input_tokens = None
    cached_input_tokens = observation.get("provider_cached_input_tokens")
    if cached_input_tokens is not None and (
        isinstance(cached_input_tokens, bool)
        or not isinstance(cached_input_tokens, int)
        or not 0 <= cached_input_tokens <= 2**63 - 1
        or (
            input_tokens is not None
            and cached_input_tokens > input_tokens
        )
    ):
        cached_input_tokens = None
    return {
        "split": trial["split"],
        "query_id": source["query_id"],
        "candidate_ids": list(source["candidate_ids"]),
        "cosine_order": list(source["cosine_order"]),
        "decision_order": normalized_order,
        "decision_status": status,
        "decision_scores": normalized_scores,
        "choice_status": choice_status,
        "choice_order": normalized_choice_order,
        "choice_probabilities": normalized_choice_probabilities,
        "choice_none_probability": choice_none_probability,
        "choice_confidence": choice_confidence,
        "score_status": score_status,
        "score_order": normalized_score_order,
        "score_values": normalized_score_values,
        "judgments": source["judgments"],
        "request_count": 1,
        "latency_ms": latency_ms,
        "provider_input_tokens": input_tokens,
        "provider_cached_input_tokens": cached_input_tokens,
        "reported_cost": None,
    }


def _active_decision_binding(profile_path=None) -> dict:
    from api_pool_store import (
        default_profile_path,
        get_profile_digest,
        get_profile_http_consent_targets,
        load_decision_binding,
    )
    from pipeline import validate_provider_base_url

    path = Path(profile_path) if profile_path is not None else default_profile_path()
    initial_profile_sha256 = get_profile_digest(path=path)
    http_slots, embedding_http = get_profile_http_consent_targets(path=path)
    binding = load_decision_binding(
        validate_provider_base_url,
        path=path,
        allow_insecure_http_slots=http_slots,
        allow_insecure_http_embedding=embedding_http,
        include_credential=False,
    )
    if binding is None:
        raise TrialStateError("Saved Gemini Decision configuration is missing.")
    profile_sha256 = get_profile_digest(path=path)
    if profile_sha256 != initial_profile_sha256:
        raise TrialStateError(
            "Saved API profile changed during trial startup; retry the operation."
        )
    if (
        binding.get("provider") != DECISION_PROVIDER
        or binding.get("protocol") != DECISION_PROTOCOL
        or binding.get("model") != DECISION_MODEL
        or binding.get("google_data_tier") not in {"paid", "free_approved"}
        or not isinstance(binding.get("grants"), list)
        or set(binding["grants"]) != {"source_text", "translation_text"}
    ):
        raise TrialStateError(
            "Saved Gemini Decision binding lacks the required model, tier, or grants."
        )
    binding["_credential_profile_path"] = str(path)
    binding["_credential_profile_sha256"] = profile_sha256
    return binding


@contextmanager
def _decision_environment(binding):
    previous = {
        key: os.environ.get(key)
        for key in (
            _DECISION_CONFIG_ENV,
            _DECISION_KEY_ENV,
            _PROVIDER_POLICY_ENV,
            "TRANSLATORAI_API_PROFILE_PATH",
            "TRANSLATORAI_API_PROFILE_SHA256",
        )
    }
    runtime_config = {
        key: value
        for key, value in binding.items()
        if key
        not in {
            "api_key",
            "credential_ref",
            "grants",
            "_credential_profile_path",
            "_credential_profile_sha256",
        }
    }
    os.environ[_DECISION_CONFIG_ENV] = json.dumps(
        runtime_config,
        ensure_ascii=False,
    )
    if isinstance(binding.get("api_key"), str) and binding["api_key"]:
        os.environ[_DECISION_KEY_ENV] = binding["api_key"]
    else:
        os.environ.pop(_DECISION_KEY_ENV, None)
    os.environ[_PROVIDER_POLICY_ENV] = json.dumps(
        {DECISION_PROVIDER: binding["grants"]},
        ensure_ascii=False,
    )
    profile_path = binding.get("_credential_profile_path")
    profile_sha256 = binding.get("_credential_profile_sha256")
    if profile_path and profile_sha256:
        os.environ["TRANSLATORAI_API_PROFILE_PATH"] = profile_path
        os.environ["TRANSLATORAI_API_PROFILE_SHA256"] = profile_sha256
    try:
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def execute_trial(
    trial: dict,
    input_sha256: str,
    output_directory,
    *,
    rerank=None,
    profile_path=None,
):
    output = Path(output_directory).resolve(strict=True)
    experiment = trial["experiment"]
    dataset_id = experiment["dataset_id"]
    if rerank is None:
        from gemini_decision import rerank_translation_memory

        rerank = rerank_translation_memory
    with TrialRunLock(output / _OUTPUT_LOCK_NAME):
        checkpoints = _checkpoint_records(output, dataset_id)
        _validate_existing_dataset(
            output / "tm-decision-gold-v6.json",
            trial,
            checkpoints,
        )
        intents = _load_intents(output, dataset_id)
        for key, (intent_path, intent) in list(intents.items()):
            if key in checkpoints:
                if checkpoints[key]["input_sha256"] != intent["input_sha256"]:
                    raise TrialStateError("Intent and checkpoint identities disagree.")
                intent_path.unlink()
                intents.pop(key)
        if intents:
            raise TrialStateError(
                "A prior request has unknown completion state; automatic resend is refused."
            )

        stem = f".d1-trial-v5-{_artifact_id(dataset_id)}"
        development_freeze = output / f"{stem}.development-freeze.json"
        if trial["split"] == "held_out":
            if not development_freeze.is_file():
                raise TrialStateError(
                    "Development must be frozen before held-out execution."
                )
            held_out_ids = {record["query_id"] for record in trial["records"]}
            development_ids = {
                query_id
                for split, query_id in checkpoints
                if split == "development"
            }
            if held_out_ids & development_ids:
                raise TrialStateError(
                    "Query IDs cannot cross development and held-out."
                )
            if not development_ids:
                raise TrialStateError("Frozen development records are missing.")
            _validate_held_out_freeze(
                trial,
                input_sha256,
                output,
                checkpoints,
            )
        elif development_freeze.exists():
            raise TrialStateError("Development data is frozen and cannot be changed.")
        elif any(split == "held_out" for split, _ in checkpoints):
            raise TrialStateError(
                "Held-out results exist; development cannot be changed."
            )

        pending = []
        for source in trial["records"]:
            key = (trial["split"], source["query_id"])
            record_digest = _sha256(_canonical_json(source))
            checkpoint = checkpoints.get(key)
            if checkpoint is not None:
                if checkpoint["input_sha256"] != record_digest:
                    raise TrialStateError("A captured query input has changed.")
                continue
            pending.append((source, record_digest))

        _write_manifest(trial, input_sha256, output)
        if not pending:
            return _write_dataset(output, trial, checkpoints)

        binding = _active_decision_binding(profile_path)
        api_timeout = parse_api_timeout(os.environ.get("API_TIMEOUT", 10.0))
        with _decision_environment(binding):
            provider_data_policy = parse_provider_data_policy(
                os.environ[_PROVIDER_POLICY_ENV]
            )
            if not os.environ.get(_DECISION_KEY_ENV):
                require_provider_data_authorized(
                    DECISION_PROVIDER,
                    {"source_text", "translation_text"},
                    provider_data_policy,
                    model_id=DECISION_MODEL,
                )
                from api_pool_runtime import get_runtime_profile_credential

                api_key = get_runtime_profile_credential("decision")
                if not api_key:
                    raise TrialStateError(
                        "Saved Gemini Decision credential is missing."
                    )
                os.environ[_DECISION_KEY_ENV] = api_key
            for source, record_digest in pending:
                checkpoint_name = _checkpoint_name(
                    dataset_id,
                    trial["split"],
                    source["query_id"],
                )
                intent_name = _intent_name(
                    dataset_id,
                    trial["split"],
                    source["query_id"],
                )
                intent_path = output / intent_name
                intent = {
                    "schema": TRIAL_CHECKPOINT_SCHEMA,
                    "dataset_id": dataset_id,
                    "split": trial["split"],
                    "query_id": source["query_id"],
                    "input_sha256": record_digest,
                    "status": "sent_unknown",
                    "created_at_utc": datetime.now(timezone.utc).isoformat(),
                }
                _write_new_artifact(output, intent_name, intent)
                observations = []
                try:
                    rerank_result = rerank(
                        source["query"],
                        source["adapter_candidates"],
                        provider_data_policy=provider_data_policy,
                        api_timeout=api_timeout,
                        observation_callback=observations.append,
                        include_choice_experiment=True,
                        include_score_experiment=True,
                    )
                except Exception:
                    if len(observations) != 1 or observations[0].get(
                        "decision_status"
                    ) != "request_error":
                        raise
                    rerank_result = None
                if len(observations) != 1:
                    raise TrialStateError(
                        "Decision request produced no unique completion observation."
                    )
                record = _record_from_observation(
                    trial,
                    source,
                    observations[0],
                )
                _validate_captured_record(
                    record,
                    trial["split"],
                    source["query_id"],
                )
                if record["decision_status"] == "promoted":
                    if not isinstance(rerank_result, list):
                        raise TrialStateError(
                            "Promoted Decision result has no ranking."
                        )
                    expected = [
                        source["cosine_order"][index]
                        for index in rerank_result
                    ]
                    if expected != record["decision_order"]:
                        raise TrialStateError(
                            "Decision result and its observation do not match."
                        )
                elif rerank_result is not None:
                    raise TrialStateError(
                        "Decision returned a ranking for a non-promoted outcome."
                    )
                checkpoint = {
                    "schema": TRIAL_CHECKPOINT_SCHEMA,
                    "dataset_id": dataset_id,
                    "split": trial["split"],
                    "query_id": source["query_id"],
                    "input_sha256": record_digest,
                    "record": record,
                }
                _write_new_artifact(output, checkpoint_name, checkpoint)
                intent_path.unlink()
                checkpoints[(trial["split"], source["query_id"])] = checkpoint
                _write_dataset(output, trial, checkpoints)

        return _write_dataset(output, trial, checkpoints)


def _write_manifest(trial: dict, input_sha256: str, output_directory: Path):
    dataset_id = trial["experiment"]["dataset_id"]
    if not isinstance(input_sha256, str) or not _SHA256.fullmatch(input_sha256):
        raise TrialInputError("Trial input digest is invalid.")
    stem = f".d1-trial-v5-{_artifact_id(dataset_id)}"
    path = output_directory / f"{stem}.manifest.json"
    manifest = {
        "schema": TRIAL_MANIFEST_SCHEMA,
        "dataset_id": dataset_id,
        "experiment": _input_experiment(trial),
        "decision_model_id": DECISION_MODEL,
        "decision_protocol_id": DECISION_PROTOCOL,
        "decision_policy_id": DECISION_POLICY_ID,
        "choice_policy_id": DECISION_CHOICE_POLICY_ID,
        "score_policy_id": DECISION_SCORE_POLICY_ID,
        "minimum_useful_score": MIN_USEFUL_PROBABILITY,
        "minimum_score_margin": MIN_PROBABILITY_MARGIN,
        "labeling_protocol_id": trial["labeling_protocol_id"],
        "labels_reviewed": True,
        f"{trial['split']}_input_sha256": input_sha256,
    }
    label_review_receipt = trial.get("label_review_receipt")
    if label_review_receipt is not None:
        manifest["label_review_receipts"] = {
            trial["split"]: label_review_receipt,
        }
    if path.exists():
        existing = _load_json_artifact(path)
        required_fields = {
            "schema",
            "dataset_id",
            "experiment",
            "decision_model_id",
            "decision_protocol_id",
            "decision_policy_id",
            "choice_policy_id",
            "score_policy_id",
            "minimum_useful_score",
            "minimum_score_margin",
            "labeling_protocol_id",
            "labels_reviewed",
        }
        digest_fields = {
            "development_input_sha256",
            "held_out_input_sha256",
        }
        optional_fields = {"label_review_receipts"}
        if (
            not isinstance(existing, dict)
            or not required_fields.issubset(existing)
            or set(existing) - required_fields - digest_fields - optional_fields
            or existing.get("schema") != TRIAL_MANIFEST_SCHEMA
            or existing.get("dataset_id") != dataset_id
            or existing.get("experiment") != _input_experiment(trial)
            or existing.get("decision_model_id") != DECISION_MODEL
            or existing.get("decision_protocol_id") != DECISION_PROTOCOL
            or existing.get("decision_policy_id") != DECISION_POLICY_ID
            or existing.get("choice_policy_id") != DECISION_CHOICE_POLICY_ID
            or existing.get("score_policy_id") != DECISION_SCORE_POLICY_ID
            or existing.get("minimum_useful_score") != MIN_USEFUL_PROBABILITY
            or existing.get("minimum_score_margin") != MIN_PROBABILITY_MARGIN
            or existing.get("labeling_protocol_id") != trial["labeling_protocol_id"]
            or existing.get("labels_reviewed") is not True
        ):
            raise TrialStateError("Trial manifest identity does not match.")
        existing_receipts = existing.get("label_review_receipts", {})
        if not isinstance(existing_receipts, dict) or not set(
            existing_receipts
        ) <= {"development", "held_out"}:
            raise TrialStateError("Trial manifest label receipt map is invalid.")
        normalized_receipts = {}
        for split_name, receipt in existing_receipts.items():
            if not isinstance(receipt, dict):
                raise TrialStateError("Trial manifest label receipt is invalid.")
            count = receipt.get("judgment_count")
            if isinstance(count, bool) or not isinstance(count, int) or count < 1:
                raise TrialStateError("Trial manifest label receipt is invalid.")
            try:
                normalized_receipts[split_name] = _validate_label_review_receipt(
                    receipt,
                    candidate_count=count,
                )
            except TrialInputError as exc:
                raise TrialStateError(
                    "Trial manifest label receipt is invalid."
                ) from exc
        current_has_receipt = trial["split"] in normalized_receipts
        current_receipt = normalized_receipts.get(trial["split"])
        if current_has_receipt and current_receipt != label_review_receipt:
            raise TrialStateError("Trial manifest label receipt does not match.")
        if not current_has_receipt and label_review_receipt is None:
            pass
        elif not current_has_receipt and label_review_receipt is not None:
            normalized_receipts[trial["split"]] = label_review_receipt
        elif current_receipt != label_review_receipt:
            raise TrialStateError("Trial manifest label receipt does not match.")
        if any(
            field in existing
            and (
                not isinstance(existing[field], str)
                or not _SHA256.fullmatch(existing[field])
            )
            for field in digest_fields
        ):
            raise TrialStateError("Trial manifest digest fields are invalid.")
        field = f"{trial['split']}_input_sha256"
        existing_digest = existing.get(field)
        if existing_digest is not None and existing_digest != input_sha256:
            raise TrialStateError("Trial input changed after capture began.")
        updated = {**existing, field: input_sha256}
        if normalized_receipts:
            updated["label_review_receipts"] = normalized_receipts
        else:
            updated.pop("label_review_receipts", None)
        write_bytes_atomically(str(path), _canonical_json(updated) + b"\n")
    else:
        _write_new_artifact(output_directory, path.name, manifest)
    return path


def freeze_development(trial: dict, input_sha256: str, output_directory):
    output = Path(output_directory).resolve(strict=True)
    dataset_id = trial["experiment"]["dataset_id"]
    with TrialRunLock(output / _OUTPUT_LOCK_NAME):
        checkpoints = _checkpoint_records(output, dataset_id)
        intents = _load_intents(output, dataset_id)
        if intents:
            raise TrialStateError("Unresolved request intents prevent freezing.")
        expected = {record["query_id"] for record in trial["records"]}
        captured = {
            query_id
            for split, query_id in checkpoints
            if split == "development"
        }
        if captured != expected:
            raise TrialStateError(
                "Every development query must have a completed checkpoint."
            )
        for record in trial["records"]:
            checkpoint = checkpoints[("development", record["query_id"])]
            if checkpoint["input_sha256"] != _sha256(_canonical_json(record)):
                raise TrialStateError("Development input changed after capture.")
        marker = {
            "schema": "translatorai.tm-decision-development-freeze.v3",
            "dataset_id": dataset_id,
            "experiment": _input_experiment(trial),
            "labeling_protocol_id": trial["labeling_protocol_id"],
            "input_sha256": input_sha256,
            "development_results_sha256": _development_digest(
                checkpoints,
                dataset_id,
            ),
        }
        marker_name = (
            f".d1-trial-v5-{_artifact_id(dataset_id)}.development-freeze.json"
        )
        marker_path = output / marker_name
        _validate_existing_dataset(
            output / "tm-decision-gold-v6.json",
            trial,
            checkpoints,
        )
        if marker_path.exists() and _load_json_artifact(marker_path) != marker:
            raise TrialStateError("Development freeze does not match.")
        _write_manifest(trial, input_sha256, output)
        result_path = _write_dataset(output, trial, checkpoints)
        if not marker_path.exists():
            _write_new_artifact(output, marker_name, marker)
        return result_path


def resolve_unknown_request(
    trial: dict,
    input_sha256: str,
    output_directory,
    query_id: str,
    resolution: str,
):
    """Resolve one sent_unknown intent without silently issuing another request."""
    if resolution not in {"confirmed_not_sent", "record_as_error"}:
        raise TrialInputError("Unknown request resolution is unsupported.")
    output = Path(output_directory).resolve(strict=True)
    dataset_id = trial["experiment"]["dataset_id"]
    with TrialRunLock(output / _OUTPUT_LOCK_NAME):
        checkpoints = _checkpoint_records(output, dataset_id)
        intents = _load_intents(output, dataset_id)
        key = (trial["split"], query_id)
        if key in checkpoints:
            raise TrialStateError("The query already has a completed checkpoint.")
        if key not in intents:
            raise TrialStateError("The selected query has no unresolved request.")
        if len(intents) != 1:
            raise TrialStateError(
                "Resolve outstanding requests one at a time before continuing."
            )
        source = next(
            (record for record in trial["records"] if record["query_id"] == query_id),
            None,
        )
        if source is None:
            raise TrialInputError("The selected query is absent from this input.")
        intent_path, intent = intents[key]
        record_digest = _sha256(_canonical_json(source))
        if intent["input_sha256"] != record_digest:
            raise TrialStateError("The selected query input differs from its intent.")
        if trial["split"] == "held_out":
            _validate_held_out_freeze(
                trial,
                input_sha256,
                output,
                checkpoints,
            )
        if resolution == "confirmed_not_sent":
            intent_path.unlink()
            return "retry_allowed_after_confirmation"

        error_record = {
            "split": trial["split"],
            "query_id": query_id,
            "candidate_ids": list(source["candidate_ids"]),
            "cosine_order": list(source["cosine_order"]),
            "decision_order": None,
            "decision_status": "request_error",
            "decision_scores": None,
            "choice_status": "request_error",
            "choice_order": None,
            "choice_probabilities": None,
            "choice_none_probability": None,
            "choice_confidence": None,
            "score_status": "request_error",
            "score_order": None,
            "score_values": None,
            "judgments": source["judgments"],
            "request_count": 1,
            "latency_ms": None,
            "provider_input_tokens": None,
            "provider_cached_input_tokens": None,
            "reported_cost": None,
        }
        checkpoint = {
            "schema": TRIAL_CHECKPOINT_SCHEMA,
            "dataset_id": dataset_id,
            "split": trial["split"],
            "query_id": query_id,
            "input_sha256": record_digest,
            "record": error_record,
        }
        _write_new_artifact(
            output,
            _checkpoint_name(dataset_id, trial["split"], query_id),
            checkpoint,
        )
        intent_path.unlink()
        checkpoints[key] = checkpoint
        _write_manifest(trial, input_sha256, output)
        _write_dataset(output, trial, checkpoints)
        return "recorded_as_request_error"


def summarize_trial(trial: dict) -> dict:
    return {
        "dataset_id": trial["experiment"]["dataset_id"],
        "split": trial["split"],
        "query_count": len(trial["records"]),
        "candidate_count": sum(
            len(record["candidate_ids"]) for record in trial["records"]
        ),
        "labeling_protocol_id": trial["labeling_protocol_id"],
        "decision_model_id": DECISION_MODEL,
        "input_text_characters": sum(
            len(record["query"])
            + sum(
                len(candidate["raw"]) + len(candidate["translated"])
                for candidate in record["candidates"].values()
            )
            for record in trial["records"]
        ),
    }


def write_initial_manifest(trial: dict, input_sha256: str, output_directory):
    return _write_manifest(
        trial,
        input_sha256,
        Path(output_directory).resolve(strict=True),
    )
