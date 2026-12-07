"""Diagnose and locally recover a legacy full-book synthesis checkpoint.

The source run is opened read-only. Recovery artifacts are written to a new,
isolated sibling directory only after exact request and source bindings pass.
No provider client, credential reader, or network call is used.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from book_bundles import load_verified_ai_book_bundle
from knowledge_batching import (
    load_tokenizer_json,
    plan_paragraph_batches,
    validate_batch_budget,
)
from knowledge_evidence_diagnostics import (
    _CATEGORIES,
    _digest,
    apply_legacy_synthesis_review,
    create_legacy_synthesis_review_template,
    diagnose_synthesis_evidence,
)
from knowledge_evidence_scope import (
    synthesis_contract_record,
    validate_synthesis_evidence_contract,
    verify_synthesis_recovery_receipt,
)
from knowledge_extraction_execution import (
    KnowledgeExtractionLedger,
    _canonical_json,
    _is_reparse_point,
)
from pipeline import (
    _default_ai_edition_config,
    _resolve_project_content_dir,
    _resolve_project_human_edition_root,
    _resolve_project_output_override,
    get_chapter_specs,
)
from scripts.auto_extract_knowledge import (
    _FULL_BOOK_CLAIM_CATEGORIES,
    _FULL_BOOK_SYSTEM_PROMPT,
    _LEGACY_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT,
    _FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT,
    _MAX_FULL_BOOK_CANDIDATE_BYTES,
    _candidate_prompt_record,
    _claims_from_synthesis_units,
    _glossary_from_candidate_units,
    _parse_provider_json_response,
    _render_full_book_batch_prompt,
    _render_full_book_synthesis_prompt_v1,
    _render_full_book_summary,
    _sha256_text,
    _units_from_batch_result,
    _validate_full_book_batch_result,
    _verified_bundle_chapter_texts,
    SourceParagraph,
    _build_provenance_manifest,
)
from story_summary_review import (
    _validate_claim_evidence_text,
    _validate_summary_provenance,
    create_summary_review_template,
)
from scripts.apply_knowledge_review import create_knowledge_review_template
from utils import (
    open_regular_file,
    resolve_child_path,
    split_paragraphs,
    write_new_child_bytes_atomically,
    write_new_child_text,
)


_STATE_BYTES = 4 * 1024 * 1024
_CONTEXT_BYTES = 64 * 1024 * 1024
_SYNTHESIS_ID = re.compile(
    r"synthesis-R001B0001-retry-([0-9]{4})\Z"
)
_RECOVERY_RECEIPT_NAME = re.compile(
    r"recovery-review(?:-[A-Za-z0-9][A-Za-z0-9._-]{0,31})?\.json\Z"
)
_RECOVERED_DRAFT_NAME = re.compile(
    r"RecoveredDraft(?:-[A-Za-z0-9][A-Za-z0-9._-]{0,31})?\Z"
)
_OUTPUT_ITEM_FIELDS = ("glossary", *_CATEGORIES)


def _read_json(path: Path, *, max_bytes: int = _STATE_BYTES) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Checkpoint recovery input must be a regular file.")
    with open_regular_file(path, binary=True) as stream:
        raw = stream.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError("Checkpoint recovery input exceeds its size limit.")
    def reject_duplicates(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("Checkpoint recovery input has duplicate fields.")
            value[key] = item
        return value

    def reject_non_finite(_value):
        raise ValueError("Checkpoint recovery input has a non-finite value.")

    value = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=reject_duplicates,
        parse_constant=reject_non_finite,
    )
    if not isinstance(value, dict):
        raise ValueError("Checkpoint recovery input must be a JSON object.")
    return value


def _digest_request(
    run_id: str,
    request_id: str,
    phase: str,
    model_id: str,
    request_payload: dict,
    *,
    supersedes_request_id: str | None = None,
    request_timeout_seconds: float | None = None,
) -> str:
    value = {
        "run_id": run_id,
        "request_id": request_id,
        "phase": phase,
        "model_id": model_id,
        "request_payload": request_payload,
    }
    if supersedes_request_id is not None:
        value["supersedes_request_id"] = supersedes_request_id
    if request_timeout_seconds is not None:
        value["request_timeout_seconds"] = request_timeout_seconds
    return hashlib.sha256(_canonical_json(value)).hexdigest()


def _same_path(left: str | Path, right: str | Path) -> bool:
    return os.path.normcase(str(Path(left).resolve(strict=False))) == os.path.normcase(
        str(Path(right).resolve(strict=False))
    )


def _select_legacy_synthesis_attempt(ledger, request_id: str) -> tuple[str, str]:
    match = _SYNTHESIS_ID.fullmatch(request_id) if isinstance(request_id, str) else None
    if match is None:
        raise ValueError("Legacy synthesis request ID must name an explicit retry.")
    requested_number = int(match.group(1))
    if requested_number < 1:
        raise ValueError("Legacy synthesis recovery requires a retry checkpoint.")

    base_request_id = "synthesis-R001B0001"
    latest_request_id, _ = ledger.next_synthesis_attempt(
        base_request_id,
        revalidate_checkpointed_failure=True,
    )
    latest_match = _SYNTHESIS_ID.fullmatch(latest_request_id)
    if latest_match is None or requested_number > int(latest_match.group(1)):
        raise ValueError(
            "Requested synthesis checkpoint is outside the validated retry lineage."
        )

    parent_request_id = (
        base_request_id
        if requested_number == 1
        else f"{base_request_id}-retry-{requested_number - 1:04d}"
    )
    intent = ledger._load_json(f"{request_id}.intent.json")
    if (
        not isinstance(intent, dict)
        or intent.get("request_id") != request_id
        or intent.get("supersedes_request_id") != parent_request_id
    ):
        raise ValueError(
            "Requested synthesis checkpoint has an invalid retry parent."
        )
    return request_id, parent_request_id


def _source_and_bundle_inputs(candidate_root: Path, identity: dict):
    workspace = candidate_root.parent.parent.parent
    if (
        candidate_root.parent.name != "Candidates"
        or candidate_root.parent.parent.name != "Knowledge"
        or workspace.parent.name != "projects"
    ):
        raise ValueError("Candidate run must be under a project Knowledge/Candidates directory.")

    edition = _default_ai_edition_config(str(workspace))
    human_root = _resolve_project_human_edition_root(str(workspace))
    output_root = _resolve_project_output_override(str(workspace)) or (
        _resolve_project_content_dir(str(workspace), "熟肉", "OUTPUT_DIR")
    )
    expected_chapter_map_sha256 = hashlib.sha256(
        json.dumps(
            edition["chapter_map"],
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    if (
        not _same_path(identity.get("source_root", ""), edition["source_root"])
        or not _same_path(identity.get("ai_root", ""), edition["ai_edition_root"])
        or not _same_path(identity.get("human_root", ""), human_root)
        or identity.get("source_manifest_path")
        != edition["source_manifest_path"]
        or identity.get("chapter_map_sha256") != expected_chapter_map_sha256
    ):
        raise ValueError("Current project source identity differs from the saved run.")

    chapters = get_chapter_specs(
        edition["source_root"],
        output_root,
        edition["chapter_map"],
        edition["source_manifest_path"],
        source_input_root=edition["ai_edition_root"],
    )
    verified_bundle = load_verified_ai_book_bundle(
        source_root=edition["source_root"],
        catalog_relative_path=identity["catalog_relative_path"],
        checkpoint_relative_path=identity["checkpoint_relative_path"],
        bundle_set_relative_path=identity["bundle_set_relative_path"],
        human_root=human_root,
        ai_root=edition["ai_edition_root"],
        manifest_relative_path="source_manifest.json",
        edition_manifest_relative_path=identity[
            "edition_manifest_relative_path"
        ],
    )
    bundle_identity = {
        key: verified_bundle.get(key)
        for key in (
            "source_snapshot_id",
            "ai_bundle_id",
            "ai_bundle_sha256",
            "bundle_set_sha256",
        )
    }
    if (
        bundle_identity != identity.get("bundle")
        or verified_bundle.get("ai_bundle_relative_path")
        != identity.get("ai_book_bundle_path")
        or verified_bundle.get("bundle_set_relative_path")
        != identity.get("bundle_set_relative_path")
    ):
        raise ValueError("Current verified book bundle differs from the saved run.")

    chapter_texts = _verified_bundle_chapter_texts(chapters, verified_bundle)
    sample_text = ""
    chapter_inputs = []
    paragraphs = []
    for source_index, chapter in enumerate(chapters, start=1):
        content = chapter_texts[chapter.source_input_file]
        header = f"\n\n--- {chapter.raw_file} ---\n\n"
        content_start = len(sample_text) + len(header)
        sample_text += header + content
        chapter_inputs.append(
            {
                "filename": chapter.raw_file,
                "tm_key": chapter.tm_key,
                "content": content,
                "content_start": content_start,
                "content_end": content_start + len(content),
                "source_index": source_index,
                "source_version_id": chapter.source_version_id,
                "raw_source_sha256": chapter.raw_source_sha256,
                "normalized_source_version_id": (
                    chapter.normalized_source_version_id
                ),
                "raw_source_version_id": chapter.raw_source_version_id,
                "source_edition_sha256": chapter.source_edition_sha256,
                "source_input_file": chapter.source_input_file,
                "chapter_position": chapter.chapter_position,
            }
        )
        for paragraph_index, text in enumerate(split_paragraphs(content), start=1):
            paragraphs.append(
                SourceParagraph(
                    source_id=f"C{source_index:04d}P{paragraph_index:05d}",
                    filename=chapter.raw_file,
                    paragraph_index=paragraph_index,
                    text=text,
                )
            )
    return (
        workspace,
        edition,
        human_root,
        verified_bundle,
        chapter_inputs,
        sample_text,
        paragraphs,
    )


def _load_candidate_run(
    candidate_dir: str | Path,
    tokenizer_json: str | Path,
    synthesis_request_id: str,
):
    candidate_path = Path(candidate_dir)
    if _is_reparse_point(candidate_path):
        raise ValueError("Candidate run directory must be a regular directory.")
    candidate_root = candidate_path.resolve(strict=True)
    if _is_reparse_point(candidate_root) or not candidate_root.is_dir():
        raise ValueError("Candidate run directory must be a regular directory.")
    run_record = _read_json(candidate_root / "run.json")
    identity = run_record.get("identity")
    if (
        run_record.get("schema_version") != 1
        or not isinstance(identity, dict)
        or not isinstance(run_record.get("run_id"), str)
        or not isinstance(run_record.get("created_at_utc"), str)
    ):
        raise ValueError("Saved extraction run record is malformed.")
    ledger = KnowledgeExtractionLedger(candidate_root, identity)
    if (
        ledger.run_id != run_record["run_id"]
        or not _same_path(identity.get("candidate_output_dir", ""), candidate_root)
    ):
        raise ValueError("Saved run identity does not match its candidate directory.")
    ledger.validate_output_directory(
        (
            "Glossary_draft.json",
            "STORY_SUMMARY_draft.md",
            "KNOWLEDGE_PROVENANCE_draft.json",
        )
    )
    if (
        identity.get("scope") != "full_book"
        or identity.get("system_prompt_sha256")
        != _sha256_text(
            _FULL_BOOK_SYSTEM_PROMPT
            + _LEGACY_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT
        )
    ):
        raise ValueError("Saved run is not bound to the expected legacy prompt.")

    tokenizer, tokenizer_sha256 = load_tokenizer_json(str(tokenizer_json))
    if tokenizer_sha256 != identity.get("tokenizer_sha256"):
        raise ValueError("Tokenizer artifact does not match the saved run.")

    (
        workspace,
        edition,
        human_root,
        verified_bundle,
        chapter_inputs,
        sample_text,
        source_paragraphs,
    ) = _source_and_bundle_inputs(candidate_root, identity)
    if len(sample_text) > identity["max_input_characters"]:
        raise ValueError("Verified source bundle exceeds the saved character limit.")
    input_token_limit = validate_batch_budget(
        context_window_tokens=identity.get("context_window_tokens"),
        max_input_tokens=identity.get("max_input_tokens"),
        max_output_tokens=identity["max_output_tokens"],
        safety_margin_tokens=identity["safety_margin_tokens"],
        message_overhead_tokens=identity["message_overhead_tokens"],
    )
    extraction_batches = plan_paragraph_batches(
        source_paragraphs,
        tokenizer=tokenizer,
        system_text=_FULL_BOOK_SYSTEM_PROMPT,
        render_user_text=_render_full_book_batch_prompt,
        input_token_limit=input_token_limit,
        message_overhead_tokens=identity["message_overhead_tokens"],
        max_provider_calls=identity["max_provider_calls"],
    )
    if not extraction_batches:
        raise ValueError("Saved run has no reconstructed extraction batches.")

    paragraph_by_id = {
        item.source_id: item for item in source_paragraphs
    }
    batch_candidates = []
    batch_claim_evidence = []
    batch_excluded_candidates = []
    batch_records = []
    for batch_index, batch in enumerate(extraction_batches, start=1):
        batch_id = f"B{batch_index:04d}"
        request_id = f"extract-{batch_id}"
        request_payload = {
            "messages": [
                {"role": "system", "content": _FULL_BOOK_SYSTEM_PROMPT},
                {"role": "user", "content": batch["user_text"]},
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": identity["max_output_tokens"],
            "generation_options": identity["generation_options"],
        }
        request_sha256 = _digest_request(
            run_record["run_id"],
            request_id,
            "extraction",
            identity["model_id"],
            request_payload,
        )
        intent = ledger._load_json(f"{request_id}.intent.json")
        checkpoint = ledger._load_json(f"{request_id}.checkpoint.json")
        failure = ledger._load_json(f"{request_id}.failure.json")
        if (
            not isinstance(intent, dict)
            or intent.get("run_id") != run_record["run_id"]
            or intent.get("request_id") != request_id
            or intent.get("phase") != "extraction"
            or intent.get("request_sha256") != request_sha256
            or not isinstance(checkpoint, dict)
            or checkpoint.get("run_id") != run_record["run_id"]
            or checkpoint.get("request_id") != request_id
            or checkpoint.get("phase") != "extraction"
            or checkpoint.get("request_sha256") != request_sha256
            or not isinstance(checkpoint.get("response_text"), str)
            or checkpoint.get("response_sha256")
            != _sha256_text(checkpoint.get("response_text", ""))
            or (
                failure is not None
                and (
                    failure.get("run_id") != run_record["run_id"]
                    or failure.get("request_id") != request_id
                    or failure.get("request_sha256") != request_sha256
                    or failure.get("status") != "response_checkpointed"
                )
            )
        ):
            raise ValueError("Extraction checkpoint failed exact request binding.")
        if checkpoint.get("finish_reason") in {"length", "content_filter"}:
            raise ValueError("Extraction checkpoint is truncated or filtered.")
        result = _parse_provider_json_response(checkpoint["response_text"])
        validated = _validate_full_book_batch_result(
            result, batch["paragraphs"], batch_index
        )
        reported_tokens = checkpoint.get("reported_prompt_tokens")
        if reported_tokens is not None and (
            type(reported_tokens) is not int
            or reported_tokens < 0
            or reported_tokens > input_token_limit
        ):
            raise ValueError("Extraction checkpoint token metadata is invalid.")
        candidates = _units_from_batch_result(validated)
        batch_candidates.extend(candidates)
        batch_claim_evidence.extend(validated["claim_evidence"])
        batch_excluded_candidates.extend(validated["excluded_candidates"])
        batch_records.append(
            {
                "batch_id": batch_id,
                "source_ids": [
                    item.source_id for item in batch["paragraphs"]
                ],
                "estimated_input_tokens": batch["input_tokens"],
                "reported_prompt_tokens": reported_tokens,
                "user_message_characters": len(batch["user_text"]),
                "user_message_sha256": _sha256_text(batch["user_text"]),
                "response_sha256": checkpoint["response_sha256"],
            }
        )
    if (
        not batch_candidates
        or sum(
            len(
                json.dumps(
                    candidate,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            )
            for candidate in batch_candidates
        )
        > _MAX_FULL_BOOK_CANDIDATE_BYTES
    ):
        raise ValueError("Reconstructed extraction candidates exceed the size limit.")

    synthesis_paragraphs = [
        SourceParagraph(
            source_id=candidate["candidate_id"],
            filename=candidate["candidate_id"],
            paragraph_index=index,
            text=json.dumps(
                _candidate_prompt_record(candidate),
                ensure_ascii=False,
                separators=(",", ":"),
            ),
        )
        for index, candidate in enumerate(batch_candidates, start=1)
    ]
    synthesis_batches = plan_paragraph_batches(
        synthesis_paragraphs,
        tokenizer=tokenizer,
        system_text=_LEGACY_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT,
        render_user_text=_render_full_book_synthesis_prompt_v1,
        input_token_limit=input_token_limit,
        message_overhead_tokens=identity["message_overhead_tokens"],
        max_provider_calls=identity["max_provider_calls"],
    )
    if len(synthesis_batches) != 1:
        raise ValueError("Legacy checkpoint does not bind one synthesis batch.")

    target, parent_request_id = _select_legacy_synthesis_attempt(
        ledger,
        synthesis_request_id,
    )
    intent = ledger._load_json(f"{target}.intent.json")
    checkpoint = ledger._load_json(f"{target}.checkpoint.json")
    failure = ledger._load_json(f"{target}.failure.json")
    batch = synthesis_batches[0]
    synthesis_timeout = (
        intent.get("request_timeout_seconds")
        if isinstance(intent, dict)
        else None
    )
    request_payload = {
        "messages": [
            {
                "role": "system",
                "content": _LEGACY_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT,
            },
            {"role": "user", "content": batch["user_text"]},
        ],
        "response_format": {"type": "json_object"},
        "max_tokens": identity["max_output_tokens"],
        "generation_options": identity["generation_options"],
    }
    if synthesis_timeout is not None:
        request_payload["request_timeout_seconds"] = synthesis_timeout
    expected_request_sha256 = _digest_request(
        run_record["run_id"],
        target,
        "synthesis",
        identity["model_id"],
        request_payload,
        supersedes_request_id=parent_request_id,
        request_timeout_seconds=synthesis_timeout,
    )
    if (
        not isinstance(intent, dict)
        or intent.get("run_id") != run_record["run_id"]
        or intent.get("request_id") != target
        or intent.get("phase") != "synthesis"
        or intent.get("supersedes_request_id") != parent_request_id
        or intent.get("request_sha256") != expected_request_sha256
        or not isinstance(checkpoint, dict)
        or checkpoint.get("run_id") != run_record["run_id"]
        or checkpoint.get("request_id") != target
        or checkpoint.get("phase") != "synthesis"
        or checkpoint.get("supersedes_request_id") != parent_request_id
        or checkpoint.get("request_sha256") != expected_request_sha256
        or not isinstance(checkpoint.get("response_text"), str)
        or checkpoint.get("response_sha256")
        != _sha256_text(checkpoint.get("response_text", ""))
        or not isinstance(failure, dict)
        or failure.get("run_id") != run_record["run_id"]
        or failure.get("request_id") != target
        or failure.get("phase") != "synthesis"
        or failure.get("request_sha256") != expected_request_sha256
        or failure.get("status") != "response_checkpointed"
        or checkpoint.get("finish_reason") in {"length", "content_filter"}
    ):
        raise ValueError("Synthesis checkpoint failed exact request binding.")
    response = _parse_provider_json_response(checkpoint["response_text"])
    candidates_by_id = {
        candidate["candidate_id"]: candidate for candidate in batch_candidates
    }
    if list(candidates_by_id) != [
        item.source_id for item in batch["paragraphs"]
    ]:
        raise ValueError("Legacy synthesis input candidate order changed.")
    report = diagnose_synthesis_evidence(
        response,
        batch_candidates,
        paragraph_by_id,
        require_candidate_mapping=True,
    )
    prompt_sha256 = _sha256_text(
        _LEGACY_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT
    )
    run_prompt_sha256 = _sha256_text(
        _FULL_BOOK_SYSTEM_PROMPT
        + _LEGACY_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT
    )
    template = create_legacy_synthesis_review_template(
        response,
        batch_candidates,
        paragraph_by_id,
        run_id=run_record["run_id"],
        request_id=target,
        request_sha256=expected_request_sha256,
        response_sha256=checkpoint["response_sha256"],
        legacy_run_prompt_sha256=run_prompt_sha256,
        legacy_prompt_sha256=prompt_sha256,
    )
    return {
        "candidate_root": candidate_root,
        "run_record": run_record,
        "identity": identity,
        "ledger": ledger,
        "tokenizer": tokenizer,
        "tokenizer_sha256": tokenizer_sha256,
        "input_token_limit": input_token_limit,
        "workspace": workspace,
        "edition": edition,
        "human_root": human_root,
        "verified_bundle": verified_bundle,
        "chapter_inputs": chapter_inputs,
        "sample_text": sample_text,
        "source_paragraphs": source_paragraphs,
        "paragraph_by_id": paragraph_by_id,
        "batch_candidates": batch_candidates,
        "batch_claim_evidence": batch_claim_evidence,
        "batch_excluded_candidates": batch_excluded_candidates,
        "batch_records": batch_records,
        "synthesis_batch": batch,
        "synthesis_request_id": target,
        "synthesis_parent_request_id": parent_request_id,
        "synthesis_request_sha256": expected_request_sha256,
        "synthesis_checkpoint": checkpoint,
        "synthesis_result": response,
        "synthesis_report": report,
        "review_template": template,
        "legacy_prompt_sha256": prompt_sha256,
        "legacy_run_prompt_sha256": run_prompt_sha256,
        "diagnostic": {
            "status": "legacy_checkpoint_verified_for_review",
            "run_id": run_record["run_id"],
            "request_id": target,
            "request_sha256": expected_request_sha256,
            "response_sha256": checkpoint["response_sha256"],
            "tokenizer_sha256": tokenizer_sha256,
            "tokenizer_compatibility": "unknown",
            "extraction_batch_count": len(batch_records),
            "input_candidate_count": len(batch_candidates),
            "synthesis_batch_count": len(synthesis_batches),
            "result_sha256": report["result_sha256"],
            "candidates_sha256": report["candidates_sha256"],
            "sources_sha256": report["sources_sha256"],
            "finding_counts": template["finding_counts"],
            "output_item_count": len(template["item_decisions"]),
            "missing_glossary_term_count": report[
                "missing_glossary_term_count"
            ],
            "extra_glossary_term_count": report[
                "extra_glossary_term_count"
            ],
            "legacy_contract_status": "not_compliant_with_v2_until_reviewed",
            "provider_calls_made": 0,
            "source_run_modified": False,
        },
    }


def _review_directory(data: dict) -> Path:
    match = _SYNTHESIS_ID.fullmatch(data["synthesis_request_id"])
    suffix = int(match.group(1))
    request_short = data["synthesis_request_sha256"][:8]
    return data["candidate_root"].parent / (
        f"{data['candidate_root'].name}-recovery-{suffix:04d}-{request_short}-review-v3"
    )


def _recovered_draft_path(data: dict, output_name: str = "RecoveredDraft") -> Path:
    if (
        not isinstance(output_name, str)
        or _RECOVERED_DRAFT_NAME.fullmatch(output_name) is None
    ):
        raise ValueError("Recovered draft output name is invalid.")
    return _review_directory(data) / output_name


def _review_context(data: dict) -> dict:
    result = data["synthesis_result"]
    candidates_by_id = {
        candidate["candidate_id"]: candidate
        for candidate in data["batch_candidates"]
    }
    referenced_candidates = {
        candidate_id
        for item in data["review_template"]["item_decisions"]
        for candidate_id in item["eligible_candidate_ids"]
    }
    referenced_candidates.update(
        candidate_id
        for item in data["review_template"]["missing_glossary_decisions"]
        for candidate_id in item["eligible_candidate_ids"]
    )
    referenced_sources = {
        source_id
        for candidate_id in referenced_candidates
        for source_id in candidates_by_id[candidate_id]["evidence_ids"]
    }
    for field in _OUTPUT_ITEM_FIELDS:
        for item in result[field]:
            if isinstance(item, dict):
                evidence = item.get("evidence_ids")
                if isinstance(evidence, list):
                    referenced_sources.update(
                        value
                        for value in evidence
                        if isinstance(value, str)
                        and value in data["paragraph_by_id"]
                    )
    source_context = {
        source_id: {
            "filename": data["paragraph_by_id"][source_id].filename,
            "paragraph_index": data["paragraph_by_id"][source_id].paragraph_index,
            "text": data["paragraph_by_id"][source_id].text,
        }
        for source_id in sorted(referenced_sources)
    }
    candidate_context = []
    for candidate_id in sorted(referenced_candidates):
        candidate = candidates_by_id[candidate_id]
        candidate_context.append(
            {
                **_candidate_prompt_record(candidate),
                "evidence": [
                    {
                        "source_id": source_id,
                        "filename": source_context[source_id]["filename"],
                        "paragraph_index": source_context[source_id][
                            "paragraph_index"
                        ],
                        "text": source_context[source_id]["text"],
                    }
                    for source_id in candidate["evidence_ids"]
                ],
            }
        )
    item_context = []
    for field in _OUTPUT_ITEM_FIELDS:
        for index, item in enumerate(result[field]):
            item_context.append(
                {
                    "field": field,
                    "index": index,
                    "item": item,
                    "proposed_evidence": [
                        {
                            "source_id": source_id,
                            **source_context[source_id],
                        }
                        for source_id in (
                            item.get("evidence_ids", [])
                            if isinstance(item, dict)
                            else []
                        )
                        if source_id in source_context
                    ],
                }
            )
    return {
        "schema_version": 1,
        "status": "local_review_context",
        "notice": (
            "Contains book-derived candidate text and cited source passages. "
            "Keep this file within the local project workspace."
        ),
        "binding": data["review_template"]["binding"],
        "items": item_context,
        "candidates": candidate_context,
    }


def _write_review_files(data: dict) -> Path:
    review_dir = _review_directory(data)
    if _is_reparse_point(review_dir) or review_dir.exists():
        raise FileExistsError("Recovery review directory already exists.")
    context = _review_context(data)
    context_text = json.dumps(
        context, ensure_ascii=False, indent=2, allow_nan=False
    )
    if len(context_text.encode("utf-8")) > _CONTEXT_BYTES:
        raise ValueError("Recovery review context exceeds its size limit.")
    diagnostic_text = json.dumps(
        data["diagnostic"],
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    )
    review_dir.mkdir()
    write_new_child_text(
        str(review_dir),
        "recovery-review.json",
        json.dumps(data["review_template"], ensure_ascii=False, indent=2),
    )
    write_new_child_text(str(review_dir), "review-context.json", context_text)
    write_new_child_text(str(review_dir), "diagnostic.json", diagnostic_text)
    return review_dir


def _read_receipt(path: Path) -> tuple[dict, bytes]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Recovery receipt must be a regular file.")
    with open_regular_file(path, binary=True) as stream:
        raw = stream.read(16 * 1024 * 1024 + 1)
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("Recovery receipt exceeds its size limit.")

    def reject_duplicates(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Recovery receipt contains duplicate fields.")
            result[key] = value
        return result

    value = json.loads(raw.decode("utf-8"), object_pairs_hook=reject_duplicates)
    if not isinstance(value, dict):
        raise ValueError("Recovery receipt must be a JSON object.")
    return value, raw


def _atomic_publish_recovered_draft(staging_root: Path, draft_root: Path) -> Path:
    staging_root = Path(staging_root)
    draft_root = Path(draft_root)
    if (
        staging_root.parent.parent != draft_root.parent
        or _is_reparse_point(staging_root.parent)
        or _is_reparse_point(staging_root)
        or not staging_root.is_dir()
    ):
        raise ValueError("Recovered draft staging directory is invalid.")
    if _is_reparse_point(draft_root) or draft_root.exists():
        raise FileExistsError("Recovered draft directory already exists.")
    os.rename(staging_root, draft_root)
    return draft_root


def _create_recovered_draft(
    data: dict,
    receipt: dict,
    receipt_raw: bytes,
    *,
    output_name: str = "RecoveredDraft",
) -> Path:
    from knowledge_contracts import (
        SYNTHESIS_EVIDENCE_CONTRACT_VERSION,
        SYNTHESIS_PROMPT_VERSION,
    )

    review_dir = _review_directory(data)
    draft_root = _recovered_draft_path(data, output_name)
    if _is_reparse_point(draft_root) or draft_root.exists():
        raise FileExistsError("Recovered draft directory already exists.")
    recovered = apply_legacy_synthesis_review(
        data["synthesis_result"],
        data["batch_candidates"],
        data["paragraph_by_id"],
        receipt,
        run_id=data["run_record"]["run_id"],
        request_id=data["synthesis_request_id"],
        request_sha256=data["synthesis_request_sha256"],
        response_sha256=data["synthesis_checkpoint"]["response_sha256"],
        legacy_run_prompt_sha256=data["legacy_run_prompt_sha256"],
        legacy_prompt_sha256=data["legacy_prompt_sha256"],
        synthesis_batch_id="R001B0001",
    )
    units = recovered["units"]
    claims, claim_evidence = _claims_from_synthesis_units(units)
    glossary = _glossary_from_candidate_units(units)
    summary = _render_full_book_summary(claims, synthesized=True)
    tokenizer_budget = {
        "tokenizer_sha256": data["tokenizer_sha256"],
        "tokenizer_compatibility": "unknown",
        "tokenizer_source_model_id": "",
        "tokenizer_artifact_id": "",
        "tokenizer_approximation_opt_in": False,
        "context_window_tokens": data["identity"]["context_window_tokens"],
        "max_output_tokens_per_request": data["identity"]["max_output_tokens"],
        "safety_margin_tokens": data["identity"]["safety_margin_tokens"],
        "message_overhead_tokens": data["identity"][
            "message_overhead_tokens"
        ],
        "max_input_tokens_per_request": data["input_token_limit"],
        "max_provider_calls": data["identity"]["max_provider_calls"],
        "provider_call_count": len(data["batch_records"]) + 1,
        "provider_attempt_count": data["ledger"].request_intent_count(),
        "extraction_provider_call_count": len(data["batch_records"]),
        "synthesis_provider_call_count": 1,
        "extraction_estimated_input_tokens": sum(
            batch["estimated_input_tokens"] for batch in data["batch_records"]
        ),
        "synthesis_estimated_input_tokens": data["synthesis_batch"][
            "input_tokens"
        ],
        "total_estimated_input_tokens": sum(
            batch["estimated_input_tokens"] for batch in data["batch_records"]
        )
        + data["synthesis_batch"]["input_tokens"],
        "batches": data["batch_records"],
        "synthesis_rounds": [
            {
                "round": 1,
                "input_candidate_count": len(data["batch_candidates"]),
                "output_candidate_count": len(units),
                "provider_call_count": 1,
                "batches": [
                    {
                        "batch_id": "R001B0001",
                        "request_id": data["synthesis_request_id"],
                        "supersedes_request_id": data[
                            "synthesis_parent_request_id"
                        ],
                        "request_sha256": data["synthesis_request_sha256"],
                        "response_sha256": data["synthesis_checkpoint"][
                            "response_sha256"
                        ],
                        "synthesis_evidence_contract_version": 1,
                        "synthesis_prompt_version": "candidate-lineage-v1",
                        "input_candidate_ids": [
                            candidate["candidate_id"]
                            for candidate in data["batch_candidates"]
                        ],
                        "output_candidate_ids": [
                            unit["candidate_id"] for unit in units
                        ],
                        "output_candidate_lineage": [
                            {
                                "candidate_id": unit["candidate_id"],
                                "input_candidate_ids": unit[
                                    "input_candidate_ids"
                                ],
                                "source_candidate_ids": sorted(
                                    set(unit["input_candidate_ids"])
                                ),
                                "evidence_ids": unit["evidence_ids"],
                            }
                            for unit in units
                        ],
                        "estimated_input_tokens": data["synthesis_batch"][
                            "input_tokens"
                        ],
                        "reported_prompt_tokens": data[
                            "synthesis_checkpoint"
                        ].get("reported_prompt_tokens"),
                        "user_message_characters": len(
                            data["synthesis_batch"]["user_text"]
                        ),
                        "user_message_sha256": _sha256_text(
                            data["synthesis_batch"]["user_text"]
                        ),
                    }
                ],
            }
        ],
        "synthesis_status": "completed",
    }
    if data["identity"].get("max_input_tokens") is not None:
        tokenizer_budget["model_max_input_tokens"] = data["identity"][
            "max_input_tokens"
        ]
    if data["identity"].get("provider_cost_estimate") is not None:
        tokenizer_budget["provider_cost_estimate"] = data["identity"][
            "provider_cost_estimate"
        ]

    receipt_filename = "synthesis-recovery-receipt.json"
    receipt_sha256 = hashlib.sha256(receipt_raw).hexdigest()
    lineage = [
        {
            "candidate_id": unit["candidate_id"],
            "input_candidate_ids": unit["input_candidate_ids"],
            "source_candidate_ids": sorted(set(unit["input_candidate_ids"])),
            "evidence_ids": unit["evidence_ids"],
        }
        for unit in units
    ]
    contract = synthesis_contract_record(
        status="legacy_response_reviewed",
        prompt_sha256=_sha256_text(_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT),
        request_records=[
            {
                "request_id": data["synthesis_request_id"],
                "request_sha256": data["synthesis_request_sha256"],
                "response_sha256": data["synthesis_checkpoint"][
                    "response_sha256"
                ],
                "contract_version": 1,
                "prompt_version": "candidate-lineage-v1",
            }
        ],
        candidate_lineage=lineage,
        recovery_receipt_sha256=receipt_sha256,
        recovery_receipt_filename=receipt_filename,
        recovery_result_sha256=receipt["binding"]["result_sha256"],
        recovery_candidates_sha256=receipt["binding"]["candidates_sha256"],
        recovery_sources_sha256=receipt["binding"]["sources_sha256"],
        legacy_run_id=data["run_record"]["run_id"],
        legacy_run_prompt_sha256=data["legacy_run_prompt_sha256"],
        legacy_prompt_sha256=data["legacy_prompt_sha256"],
        legacy_request_sha256=data["synthesis_request_sha256"],
        legacy_response_sha256=data["synthesis_checkpoint"][
            "response_sha256"
        ],
    )
    provenance = _build_provenance_manifest(
        data["chapter_inputs"],
        data["sample_text"],
        glossary,
        data["identity"]["model_id"],
        data["identity"]["provider_id"],
        reading_scope="all_configured_chapters",
        input_character_limit=data["identity"]["max_input_characters"],
        token_budget=tokenizer_budget,
        claim_evidence=claim_evidence,
        book_bundle=data["verified_bundle"],
        generated_at_utc=data["run_record"]["created_at_utc"],
        synthesis_evidence_contract=contract,
    )
    provenance["batch_claim_evidence"] = data["batch_claim_evidence"]
    provenance["batch_excluded_candidates"] = data[
        "batch_excluded_candidates"
    ]
    provenance["batch_candidate_evidence"] = [
        {
            "candidate_id": candidate["candidate_id"],
            "evidence_ids": candidate["evidence_ids"],
        }
        for candidate in data["batch_candidates"]
    ]
    _validate_summary_provenance(provenance)
    _validate_claim_evidence_text(provenance, summary)

    glossary_text = json.dumps(dict(glossary), ensure_ascii=False, indent=2)
    provenance_text = json.dumps(provenance, ensure_ascii=False, indent=2)
    artifacts = {
        "Glossary_draft.json": glossary_text,
        "STORY_SUMMARY_draft.md": summary,
        "KNOWLEDGE_PROVENANCE_draft.json": provenance_text,
    }
    if any(len(value.encode("utf-8")) > 16 * 1024 * 1024 for value in artifacts.values()):
        raise ValueError("Recovered draft artifact exceeds the configured size limit.")
    with tempfile.TemporaryDirectory(
        prefix=".recovered-draft-stage-",
        dir=str(review_dir),
    ) as staging_parent:
        staging_root = Path(staging_parent) / "RecoveredDraft"
        staging_root.mkdir()
        write_new_child_bytes_atomically(
            str(staging_root),
            receipt_filename,
            receipt_raw,
        )
        verify_synthesis_recovery_receipt(str(staging_root), provenance)
        for filename, content in artifacts.items():
            write_new_child_text(str(staging_root), filename, content)
        create_knowledge_review_template(
            str(staging_root),
            "review-template.json",
        )
        create_summary_review_template(
            str(staging_root),
            "summary-review.json",
        )
        _atomic_publish_recovered_draft(staging_root, draft_root)
    return draft_root


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Read-only diagnose or locally recover a legacy synthesis checkpoint."
        )
    )
    parser.add_argument("--candidate-dir", required=True)
    parser.add_argument("--tokenizer-json", required=True)
    parser.add_argument(
        "--request-id",
        required=True,
        help="Exact legacy synthesis retry request to diagnose or recover.",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--diagnose", action="store_true")
    mode.add_argument("--create-review", action="store_true")
    mode.add_argument("--apply-review", action="store_true")
    parser.add_argument("--receipt", help="Approved recovery receipt JSON.")
    parser.add_argument(
        "--output-name",
        default="RecoveredDraft",
        help="Create-only recovered draft directory name.",
    )
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _parse_args(argv)
    if args.apply_review and not args.receipt:
        raise ValueError("--apply-review requires --receipt.")
    if not args.apply_review and args.receipt:
        raise ValueError("--receipt requires --apply-review.")
    if not args.apply_review and args.output_name != "RecoveredDraft":
        raise ValueError("--output-name requires --apply-review.")
    data = _load_candidate_run(
        args.candidate_dir,
        args.tokenizer_json,
        args.request_id,
    )
    if args.diagnose:
        print(json.dumps(data["diagnostic"], ensure_ascii=False, indent=2))
        return 0
    if args.create_review:
        review_dir = _write_review_files(data)
        report = {
            **data["diagnostic"],
            "review_directory": str(review_dir),
            "review_template": "recovery-review.json",
            "review_context": "review-context.json",
            "review_files_written": 3,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    receipt_path = Path(args.receipt).resolve(strict=True)
    review_dir = _review_directory(data).resolve(strict=True)
    if (
        receipt_path.parent != review_dir
        or _RECOVERY_RECEIPT_NAME.fullmatch(receipt_path.name) is None
    ):
        raise ValueError(
            "Receipt must be a versioned file in the isolated recovery review directory."
        )
    receipt, receipt_raw = _read_receipt(receipt_path)
    draft_root = _create_recovered_draft(
        data,
        receipt,
        receipt_raw,
        output_name=args.output_name,
    )
    print(
        json.dumps(
            {
                "status": "recovered_draft_created",
                "draft_directory": str(draft_root),
                "provider_calls_made": 0,
                "source_run_modified": False,
                "standard_review_templates": [
                    "review-template.json",
                    "summary-review.json",
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"Checkpoint recovery stopped: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
