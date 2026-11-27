"""Offline, rank-blind human labeling for Gemini Decision trial inputs."""

from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Callable, TextIO

from tm_decision_trial import (
    LABEL_REVIEW_RECEIPT_SCHEMA,
    TRIAL_SCHEMA,
    TRIAL_SCHEMA_V2,
    TrialInputError,
    validate_trial_input,
)
from tm_decision_evaluation import reject_duplicate_json_keys
from tm_reusability_rubric import (
    TM_REUSABILITY_SCORE_CRITERIA,
    TM_REUSABILITY_SCORE_LABEL_SCHEMA,
    TM_REUSABILITY_SCORE_POLICY_ID,
)


LABEL_SHEET_SCHEMA = "translatorai.tm-decision-label-sheet.v1"
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_MAX_INPUT_BYTES = 10 * 1024 * 1024


class LabelSheetError(ValueError):
    """A label worksheet is malformed or cannot be safely reviewed."""


class LabelingCancelled(RuntimeError):
    """The reviewer explicitly cancelled the local labeling session."""


class NeedsAdjudication(RuntimeError):
    """The reviewer could not make a binary judgment from the shown evidence."""


def _canonical_json(value) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def validate_label_sheet(dataset):
    """Validate a rank-free worksheet using the existing Decision data contract."""
    root_fields = {
        "schema",
        "experiment",
        "split",
        "labeling_protocol_id",
        "records",
    }
    if (
        not isinstance(dataset, dict)
        or set(dataset) != root_fields
        or dataset.get("schema") != LABEL_SHEET_SCHEMA
    ):
        raise LabelSheetError("Label worksheet fields or schema are unsupported.")
    if not isinstance(dataset["records"], list):
        raise LabelSheetError("Label worksheet records must be a list.")

    trial_records = []
    for position, record in enumerate(dataset["records"], start=1):
        if not isinstance(record, dict) or set(record) != {
            "query_id",
            "query",
            "candidate_ids",
            "cosine_order",
            "candidates",
        }:
            raise LabelSheetError(
                f"Worksheet query {position} fields do not match the schema."
            )
        candidate_ids = record["candidate_ids"]
        if not isinstance(candidate_ids, list):
            raise LabelSheetError(
                f"Worksheet query {position} candidate IDs are invalid."
            )
        trial_records.append(
            {
                **record,
                "judgments": {
                    candidate_id: {
                        "relevant": False,
                        "translation_faithful": False,
                    }
                    for candidate_id in candidate_ids
                },
            }
        )
    trial_data = {
        "schema": TRIAL_SCHEMA,
        "experiment": dataset["experiment"],
        "split": dataset["split"],
        "labels_reviewed": True,
        "labeling_protocol_id": dataset["labeling_protocol_id"],
        "records": trial_records,
    }
    try:
        validated = validate_trial_input(trial_data)
    except TrialInputError as exc:
        raise LabelSheetError("Label worksheet values are invalid.") from exc

    records = []
    for record in validated["records"]:
        records.append(
            {
                "query_id": record["query_id"],
                "query": record["query"],
                "candidate_ids": list(record["candidate_ids"]),
                "cosine_order": list(record["cosine_order"]),
                "candidates": {
                    candidate_id: record["candidates"][candidate_id]
                    for candidate_id in record["candidate_ids"]
                },
            }
        )
    return {
        "experiment": validated["experiment"],
        "split": validated["split"],
        "labeling_protocol_id": validated["labeling_protocol_id"],
        "records": records,
    }


def load_label_sheet(path):
    """Load a bounded UTF-8 worksheet and return its content digest."""
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise LabelSheetError("Label worksheet could not be read.") from exc
    if len(raw) > _MAX_INPUT_BYTES:
        raise LabelSheetError("Label worksheet exceeds the 10 MiB size limit.")
    try:
        parsed = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=reject_duplicate_json_keys,
        )
    except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise LabelSheetError("Label worksheet must be valid UTF-8 JSON.") from exc
    return validate_label_sheet(parsed), hashlib.sha256(raw).hexdigest()


def _ask_binary_label(prompt: str, input_fn: Callable[[str], str]) -> bool:
    while True:
        value = input_fn(prompt).strip().casefold()
        if value in {"y", "yes"}:
            return True
        if value in {"n", "no"}:
            return False
        if value in {"u", "unsure"}:
            raise NeedsAdjudication(
                "A judgment is uncertain; no completed Decision trial input was produced."
            )
        if value in {"q", "quit"}:
            raise LabelingCancelled("Labeling cancelled.")
        raise ValueError("Enter y, n, u, or q.")


def _ask_reusability_score(input_fn: Callable[[str], str]) -> int:
    while True:
        value = input_fn(
            "Overall reusability score, 0-4 [u uncertain/q cancel] > "
        ).strip().casefold()
        if value in {"0", "1", "2", "3", "4"}:
            return int(value)
        if value in {"u", "unsure"}:
            raise NeedsAdjudication(
                "A reusability score is uncertain; no completed labels were produced."
            )
        if value in {"q", "quit"}:
            raise LabelingCancelled("Labeling cancelled.")
        raise ValueError("Enter 0, 1, 2, 3, 4, u, or q.")


def review_label_sheet_with_scores(
    worksheet: dict,
    worksheet_sha256: str,
    reviewer_label: str,
    *,
    input_fn: Callable[[str], str] = input,
    output: TextIO,
    shuffle: Callable[[list], None],
    reviewed_at_utc: str | None = None,
) -> tuple[dict, dict]:
    """Collect binary and rubric judgments while hiding rank and model output."""
    if not _IDENTIFIER.fullmatch(reviewer_label):
        raise LabelSheetError("Reviewer label must be a short opaque ASCII ID.")
    if not _SHA256.fullmatch(worksheet_sha256):
        raise LabelSheetError("Worksheet digest is invalid.")
    if reviewed_at_utc is None:
        reviewed_at_utc = (
            datetime.now(timezone.utc)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z")
        )

    judgments_by_query = {}
    score_judgments_by_query = {}
    judgment_count = 0
    print("Human reusability score rubric:", file=output)
    for score, description in enumerate(TM_REUSABILITY_SCORE_CRITERIA):
        print(f"{score}: {description}", file=output)
    for query_position, record in enumerate(worksheet["records"], start=1):
        print(
            f"\nQuery {query_position}/{len(worksheet['records'])}",
            file=output,
        )
        print(record["query"], file=output)
        display_ids = list(record["candidate_ids"])
        shuffle(display_ids)
        query_judgments = {}
        query_score_judgments = {}
        for candidate_position, candidate_id in enumerate(display_ids, start=1):
            candidate = record["candidates"][candidate_id]
            print(f"\nCandidate {candidate_position}", file=output)
            print(f"Source:\n{candidate['raw']}", file=output)
            print(f"Translation:\n{candidate['translated']}", file=output)
            relevant = _ask_binary_label(
                "Relevant to this query? [y/n/u uncertain/q cancel] > ",
                input_fn,
            )
            faithful = _ask_binary_label(
                "Translation faithful to the source? [y/n/u uncertain/q cancel] > ",
                input_fn,
            )
            reusability_score = _ask_reusability_score(input_fn)
            query_judgments[candidate_id] = {
                "relevant": relevant,
                "translation_faithful": faithful,
            }
            query_score_judgments[candidate_id] = {
                "relevant": relevant,
                "translation_faithful": faithful,
                "reusability_score": reusability_score,
            }
            judgment_count += 1
        judgments_by_query[record["query_id"]] = query_judgments
        score_judgments_by_query[record["query_id"]] = query_score_judgments

    labeled_records = []
    score_label_records = []
    for record in worksheet["records"]:
        labeled_records.append(
            {
                **record,
                "judgments": judgments_by_query[record["query_id"]],
            }
        )
        score_label_records.append(
            {
                "query_id": record["query_id"],
                "candidate_ids": list(record["candidate_ids"]),
                "judgments": score_judgments_by_query[record["query_id"]],
            }
        )
    receipt = {
        "schema": LABEL_REVIEW_RECEIPT_SCHEMA,
        "reviewer_label": reviewer_label,
        "reviewed_at_utc": reviewed_at_utc,
        "worksheet_sha256": worksheet_sha256,
        "judgment_count": judgment_count,
    }
    labeled = {
        "schema": TRIAL_SCHEMA_V2,
        "experiment": worksheet["experiment"],
        "split": worksheet["split"],
        "labels_reviewed": True,
        "labeling_protocol_id": worksheet["labeling_protocol_id"],
        "label_review_receipt": receipt,
        "records": labeled_records,
    }
    try:
        validate_trial_input(labeled)
    except TrialInputError as exc:
        raise LabelSheetError(
            "Completed labels do not match the Decision trial contract."
        ) from exc
    score_labels = {
        "schema": TM_REUSABILITY_SCORE_LABEL_SCHEMA,
        "experiment": dict(worksheet["experiment"]),
        "split": worksheet["split"],
        "labels_reviewed": True,
        "labeling_protocol_id": worksheet["labeling_protocol_id"],
        "score_policy_id": TM_REUSABILITY_SCORE_POLICY_ID,
        "label_review_receipt": dict(receipt),
        "records": score_label_records,
    }
    return labeled, score_labels


def review_label_sheet(
    worksheet: dict,
    worksheet_sha256: str,
    reviewer_label: str,
    *,
    input_fn: Callable[[str], str] = input,
    output: TextIO,
    shuffle: Callable[[list], None],
    reviewed_at_utc: str | None = None,
) -> dict:
    """Collect labels and return the backward-compatible trial input."""
    trial, _ = review_label_sheet_with_scores(
        worksheet,
        worksheet_sha256,
        reviewer_label,
        input_fn=input_fn,
        output=output,
        shuffle=shuffle,
        reviewed_at_utc=reviewed_at_utc,
    )
    return trial


def serialize_labeled_trial(dataset) -> bytes:
    return _canonical_json(dataset) + b"\n"


def serialize_human_score_labels(dataset) -> bytes:
    return _canonical_json(dataset) + b"\n"
