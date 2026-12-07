"""Read-only, content-free diagnosis for a saved synthesis checkpoint."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from knowledge_extraction_execution import (
    KnowledgeExtractionLedger,
    _is_reparse_point,
    _reject_duplicate_keys,
    _reject_non_finite,
)
from utils import open_regular_file, resolve_child_path


_SYNTHESIS_REQUEST_ID = re.compile(
    r"(synthesis-R[0-9]{3}B[0-9]{4})(?:-retry-([0-9]{4}))?\Z"
)
_STATE_BYTES = 4 * 1024 * 1024


def _validate_request_retry_lineage(
    ledger: KnowledgeExtractionLedger,
    request_id: str,
) -> None:
    match = _SYNTHESIS_REQUEST_ID.fullmatch(request_id)
    if match is None:
        raise ValueError("Synthesis request ID is invalid.")

    base_request_id = match.group(1)
    requested_attempt = int(match.group(2) or "0")
    next_request_id, _ = ledger.next_synthesis_attempt(
        base_request_id,
        retry_checkpointed_failure=True,
    )
    next_match = _SYNTHESIS_REQUEST_ID.fullmatch(next_request_id)
    if next_match is None or requested_attempt > int(next_match.group(2) or "0"):
        raise ValueError("Synthesis request is outside the validated retry lineage.")

    expected_parent = (
        None
        if requested_attempt == 0
        else (
            base_request_id
            if requested_attempt == 1
            else f"{base_request_id}-retry-{requested_attempt - 1:04d}"
        )
    )
    intent = ledger._load_json(f"{request_id}.intent.json")
    if (
        not isinstance(intent, dict)
        or intent.get("request_id") != request_id
        or intent.get("supersedes_request_id") != expected_parent
    ):
        raise ValueError("Synthesis request retry parent is invalid.")


def _read_run_record(candidate_root: Path) -> dict:
    path = resolve_child_path(
        str(candidate_root),
        "run.json",
        allow_missing=False,
    )
    if _is_reparse_point(path) or not path.is_file():
        raise ValueError("Synthesis run record must be a regular file.")
    with open_regular_file(path, binary=True) as stream:
        raw = stream.read(_STATE_BYTES + 1)
    if len(raw) > _STATE_BYTES:
        raise ValueError("Synthesis run record exceeds the size limit.")
    value = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=_reject_duplicate_keys,
        parse_constant=_reject_non_finite,
    )
    if not isinstance(value, dict):
        raise ValueError("Synthesis run record must be a JSON object.")
    return value


def diagnose_synthesis_checkpoint(
    candidate_dir: str | Path,
    request_id: str,
) -> dict:
    requested_root = Path(candidate_dir)
    if _is_reparse_point(requested_root):
        raise ValueError("Synthesis candidate directory must not be a link.")
    candidate_root = requested_root.resolve(strict=True)
    if not candidate_root.is_dir():
        raise ValueError("Synthesis candidate path must be a directory.")
    if not isinstance(request_id, str) or not _SYNTHESIS_REQUEST_ID.fullmatch(
        request_id
    ):
        raise ValueError("Synthesis request ID is invalid.")

    run_record = _read_run_record(candidate_root)
    identity = run_record.get("identity")
    if not isinstance(identity, dict):
        raise ValueError("Synthesis run identity is invalid.")
    ledger = KnowledgeExtractionLedger(candidate_root, identity)
    if (
        run_record.get("schema_version") != 1
        or run_record.get("run_id") != ledger.run_id
        or not isinstance(run_record.get("created_at_utc"), str)
    ):
        raise ValueError("Synthesis run identity does not match its record.")
    ledger.validate_output_directory(
        (
            "Glossary_draft.json",
            "STORY_SUMMARY_draft.md",
            "KNOWLEDGE_PROVENANCE_draft.json",
        )
    )
    _validate_request_retry_lineage(ledger, request_id)

    intent = ledger._load_json(f"{request_id}.intent.json")
    checkpoint = ledger._load_json(f"{request_id}.checkpoint.json")
    failure = ledger._load_json(f"{request_id}.failure.json")
    if not isinstance(intent, dict) or not isinstance(checkpoint, dict):
        raise ValueError("Synthesis intent or response checkpoint is missing.")
    if not isinstance(failure, dict):
        raise ValueError("Synthesis failure record is missing.")

    request_sha256 = intent.get("request_sha256")
    response_text = checkpoint.get("response_text")
    if (
        intent.get("schema_version") != 1
        or intent.get("run_id") != ledger.run_id
        or intent.get("request_id") != request_id
        or intent.get("phase") != "synthesis"
        or not isinstance(request_sha256, str)
        or not re.fullmatch(r"[0-9a-f]{64}", request_sha256)
        or checkpoint.get("schema_version") != 1
        or checkpoint.get("run_id") != ledger.run_id
        or checkpoint.get("request_id") != request_id
        or checkpoint.get("phase") != "synthesis"
        or checkpoint.get("request_sha256") != request_sha256
        or checkpoint.get("supersedes_request_id")
        != intent.get("supersedes_request_id")
        or not isinstance(response_text, str)
        or checkpoint.get("response_sha256")
        != hashlib.sha256(response_text.encode("utf-8")).hexdigest()
        or failure.get("schema_version") != 1
        or failure.get("run_id") != ledger.run_id
        or failure.get("request_id") != request_id
        or failure.get("phase") != "synthesis"
        or failure.get("request_sha256") != request_sha256
        or failure.get("supersedes_request_id")
        != intent.get("supersedes_request_id")
        or failure.get("status") != "response_checkpointed"
    ):
        raise ValueError("Synthesis checkpoint lineage is invalid.")

    finish_reason = checkpoint.get("finish_reason")
    if finish_reason == "length":
        disposition = "rejected_incomplete"
    elif finish_reason == "content_filter":
        disposition = "rejected_filtered"
    else:
        disposition = "requires_contract_validation"
    contract_version = intent.get("synthesis_evidence_contract_version")
    prompt_version = intent.get("synthesis_prompt_version")
    version_metadata_status = (
        "recorded"
        if (
            isinstance(contract_version, (int, str))
            and not isinstance(contract_version, bool)
            and isinstance(prompt_version, str)
        )
        else "not_recorded_in_intent"
    )
    batch_policy_version = intent.get("synthesis_batch_policy_version")
    max_candidates_per_batch = intent.get(
        "synthesis_max_candidates_per_batch"
    )
    if batch_policy_version is None and max_candidates_per_batch is None:
        batch_policy_metadata_status = "not_recorded_in_intent"
    elif (
        isinstance(batch_policy_version, str)
        and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", batch_policy_version)
        and isinstance(max_candidates_per_batch, int)
        and not isinstance(max_candidates_per_batch, bool)
        and 1 <= max_candidates_per_batch <= 500
    ):
        batch_policy_metadata_status = "recorded"
    else:
        batch_policy_metadata_status = "invalid_in_intent"
    return {
        "diagnostic_schema_version": 1,
        "candidate_run_id": ledger.run_id,
        "request_id": request_id,
        "supersedes_request_id": intent.get("supersedes_request_id"),
        "request_sha256": request_sha256,
        "response_sha256": checkpoint["response_sha256"],
        "response_bytes": len(response_text.encode("utf-8")),
        "finish_reason": finish_reason,
        "reported_prompt_tokens": checkpoint.get("reported_prompt_tokens"),
        "intent_status": intent.get("status"),
        "failure_status": failure["status"],
        "retry_lineage_status": "validated",
        "request_sha256_status": (
            "cross_file_consistent_payload_not_recomputed"
        ),
        "request_sha256_recomputed": False,
        "failure_type": failure.get("error_type"),
        "contract_version": contract_version,
        "prompt_version": prompt_version,
        "version_metadata_status": version_metadata_status,
        "synthesis_batch_policy_version": batch_policy_version,
        "synthesis_max_candidates_per_batch": max_candidates_per_batch,
        "batch_policy_metadata_status": batch_policy_metadata_status,
        "checkpoint_integrity": "verified",
        "checkpoint_integrity_scope": (
            "run_retry_response_and_request_digest_cross_file_bindings"
        ),
        "response_disposition": disposition,
        "mapping_review": "not_performed",
        "release_eligible": False,
        "provider_calls_during_diagnosis": 0,
        "source_run_modified": False,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only diagnosis for a stored synthesis response checkpoint."
    )
    parser.add_argument("--candidate-dir", required=True)
    parser.add_argument("--request-id", required=True)
    args = parser.parse_args(argv)
    try:
        report = diagnose_synthesis_checkpoint(
            args.candidate_dir,
            args.request_id,
        )
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        print(
            f"Synthesis checkpoint diagnosis failed ({type(exc).__name__}).",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
