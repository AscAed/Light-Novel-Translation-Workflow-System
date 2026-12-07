"""Strict item-level evidence scope for synthesis v2.

This validator does not authenticate sources, review semantics, or publish
artifacts. Callers must first verify the source bundle and request lineage.
"""

from copy import deepcopy
import hashlib
import json
import re
from datetime import datetime, timedelta

from knowledge_contracts import (
    SYNTHESIS_EVIDENCE_CONTRACT_VERSION,
    SYNTHESIS_PROMPT_VERSION,
)


_CLAIM_FIELDS = {
    "summary_claims": "summary",
    "worldbuilding_claims": "worldbuilding",
    "narrative_voice_claims": "narrative_voice",
}
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_SOURCE_ID = re.compile(r"C[0-9]{4}P[0-9]{5}\Z")
_CANDIDATE_ID = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")
_GLOSSARY_CANDIDATE_ID = re.compile(
    r"(?:B[0-9]{4}|C[0-9]{4}P[0-9]{5})-glossary-[0-9]{4}\Z"
)
_REVIEWER_ID = re.compile(r"[A-Za-z0-9_.:@-]{1,128}\Z")
_RECEIPT_ISSUES = {
    "invalid_item",
    "missing_evidence",
    "invalid_or_missing_source",
    "outside_synthesis_input",
    "outside_related_candidates",
    "missing_candidate_mapping",
    "outside_glossary_inputs",
}


def _reject_duplicate_json_keys(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Legacy synthesis receipt has duplicate fields.")
        value[key] = item
    return value


def synthesis_evidence_contract_sha256(contract):
    payload = json.dumps(
        contract,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def synthesis_evidence_contract_required(provenance):
    """Return whether a complete bundle-bound book release requires lineage."""
    if not isinstance(provenance, dict):
        return False
    coverage = provenance.get("input_coverage")
    return (
        provenance.get("book_bundle") is not None
        and isinstance(coverage, dict)
        and coverage.get("scope") == "all_configured_chapters"
    )


def validate_synthesis_scope(
    result,
    candidates,
    paragraph_by_id,
    batch_id,
    *,
    allow_reviewed_glossary_exclusions=False,
):
    """Validate a v2 response and return canonical units with candidate IDs."""
    from scripts.auto_extract_knowledge import (
        _validate_evidence_ids,
        _validate_full_book_synthesis_result,
    )

    if (
        not isinstance(result, dict)
        or set(result) != {"glossary", *_CLAIM_FIELDS}
        or not isinstance(candidates, list)
        or not isinstance(paragraph_by_id, dict)
        or not isinstance(allow_reviewed_glossary_exclusions, bool)
    ):
        raise ValueError("Invalid synthesis scope inputs.")

    candidate_by_id = {}
    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ValueError("Invalid synthesis candidate.")
        candidate_id = candidate.get("candidate_id")
        if not isinstance(candidate_id, str) or not candidate_id or candidate_id in candidate_by_id:
            raise ValueError("Synthesis candidate IDs must be unique.")
        if (
            candidate.get("kind") not in {"glossary", "claim"}
            or not isinstance(candidate.get("evidence_ids"), list)
            or not candidate["evidence_ids"]
        ):
            raise ValueError("Synthesis candidate is malformed.")
        source_rows = _validate_evidence_ids(
            candidate.get("evidence_ids"), paragraph_by_id, "candidate evidence"
        )
        canonical_ids = [row["source_id"] for row in source_rows]
        if canonical_ids != candidate["evidence_ids"]:
            raise ValueError("Candidate evidence IDs must already be canonical.")
        candidate_by_id[candidate_id] = candidate

    legacy_result = deepcopy(result)
    candidate_refs = []
    glossary_terms = set()
    for field in ("glossary", *_CLAIM_FIELDS):
        if not isinstance(result[field], list):
            raise ValueError("Synthesis items must be arrays.")
        for index, item in enumerate(result[field]):
            if not isinstance(item, dict):
                raise ValueError("Synthesis item must be an object.")
            expected = (
                {"src", "dst", "info", "evidence_ids", "candidate_ids"}
                if field == "glossary" else
                {"text", "evidence_ids", "candidate_ids"}
            )
            if set(item) != expected:
                raise ValueError("Synthesis item requires explicit candidate IDs.")
            refs = item["candidate_ids"]
            if (
                not isinstance(refs, list) or not refs
                or any(not isinstance(ref, str) or not ref for ref in refs)
                or len(set(refs)) != len(refs)
                or any(ref not in candidate_by_id for ref in refs)
            ):
                raise ValueError("Synthesis candidate references are invalid.")
            if field == "glossary":
                src = item["src"]
                if not isinstance(src, str) or src in glossary_terms:
                    raise ValueError("Synthesis glossary source must be unique.")
                glossary_terms.add(src)
            selected = [candidate_by_id[ref] for ref in refs]
            for candidate in selected:
                if field == "glossary":
                    if (
                        candidate.get("kind") != "glossary"
                        or candidate.get("src") != item.get("src")
                        or candidate.get("dst") != item.get("dst")
                    ):
                        raise ValueError("Glossary candidate does not match item.")
                elif (
                    candidate.get("kind") != "claim"
                    or candidate.get("category") != _CLAIM_FIELDS[field]
                ):
                    raise ValueError("Claim candidate does not match category.")
            evidence = {
                row["source_id"]
                for row in _validate_evidence_ids(
                    item.get("evidence_ids"),
                    paragraph_by_id,
                    (
                        "synthesis glossary evidence"
                        if field == "glossary"
                        else f"synthesis {field} evidence"
                    ),
                )
            }
            selected_evidence = [set(candidate["evidence_ids"]) for candidate in selected]
            if (
                not evidence.issubset(set().union(*selected_evidence))
                or any(not evidence.intersection(ids) for ids in selected_evidence)
            ):
                raise ValueError("Synthesis evidence is outside referenced candidates.")
            del legacy_result[field][index]["candidate_ids"]
            candidate_refs.append(list(refs))

    units = _validate_full_book_synthesis_result(
        legacy_result,
        candidates,
        paragraph_by_id,
        batch_id,
        allow_reviewed_glossary_exclusions=(
            allow_reviewed_glossary_exclusions
        ),
    )
    if len(units) != len(candidate_refs):
        raise ValueError("Synthesis scope output count is inconsistent.")
    for unit, refs in zip(units, candidate_refs):
        unit["input_candidate_ids"] = refs
    return units


def synthesis_contract_record(
    *,
    status,
    prompt_sha256,
    request_records,
    candidate_lineage,
    recovery_receipt_sha256=None,
    recovery_receipt_filename=None,
    recovery_result_sha256=None,
    recovery_candidates_sha256=None,
    recovery_sources_sha256=None,
    legacy_run_id=None,
    legacy_run_prompt_sha256=None,
    legacy_prompt_sha256=None,
    legacy_request_sha256=None,
    legacy_response_sha256=None,
):
    """Create the durable synthesis contract record used by reviews and release."""
    if status not in {
        "provider_v2",
        "not_required_single_batch",
        "legacy_response_reviewed",
    }:
        raise ValueError("Synthesis evidence contract status is invalid.")
    if (
        not isinstance(prompt_sha256, str)
        or len(prompt_sha256) != 64
        or any(character not in "0123456789abcdef" for character in prompt_sha256)
    ):
        raise ValueError("Synthesis prompt digest is invalid.")
    if not isinstance(request_records, list) or not isinstance(candidate_lineage, list):
        raise ValueError("Synthesis evidence contract records are invalid.")
    value = {
        "contract_version": SYNTHESIS_EVIDENCE_CONTRACT_VERSION,
        "prompt_version": SYNTHESIS_PROMPT_VERSION,
        "status": status,
        "prompt_sha256": prompt_sha256,
        "requests": request_records,
        "candidate_lineage": candidate_lineage,
    }
    if status == "legacy_response_reviewed":
        for field, digest in (
            ("recovery_receipt_sha256", recovery_receipt_sha256),
            ("recovery_result_sha256", recovery_result_sha256),
            ("recovery_candidates_sha256", recovery_candidates_sha256),
            ("recovery_sources_sha256", recovery_sources_sha256),
            ("legacy_run_prompt_sha256", legacy_run_prompt_sha256),
            ("legacy_prompt_sha256", legacy_prompt_sha256),
            ("legacy_request_sha256", legacy_request_sha256),
            ("legacy_response_sha256", legacy_response_sha256),
        ):
            if (
                not isinstance(digest, str)
                or len(digest) != 64
                or any(character not in "0123456789abcdef" for character in digest)
            ):
                raise ValueError("Legacy synthesis recovery binding is invalid.")
            value[field] = digest
        if (
            not isinstance(recovery_receipt_filename, str)
            or re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\.json",
                recovery_receipt_filename,
            )
            is None
            or not isinstance(legacy_run_id, str)
            or not legacy_run_id
            or len(legacy_run_id) > 160
        ):
            raise ValueError("Legacy synthesis recovery identity is invalid.")
        value["recovery_receipt_filename"] = recovery_receipt_filename
        value["legacy_run_id"] = legacy_run_id
    return value


def validate_synthesis_evidence_contract(provenance):
    """Validate v2 synthesis lineage against the persisted extraction rounds."""
    token_budget = provenance.get("token_budget") if isinstance(provenance, dict) else None
    if not isinstance(token_budget, dict):
        if isinstance(provenance, dict) and provenance.get(
            "synthesis_evidence_contract"
        ) is not None:
            raise ValueError("Synthesis contract has no token-budget provenance.")
        if synthesis_evidence_contract_required(provenance):
            raise ValueError(
                "Bundle-bound full-book knowledge requires synthesis evidence provenance."
            )
        return None
    contract = provenance.get("synthesis_evidence_contract")
    synthesis_status = token_budget.get("synthesis_status")
    if (
        synthesis_status == "completed"
        or synthesis_evidence_contract_required(provenance)
    ) and not isinstance(contract, dict):
        raise ValueError("Synthesized knowledge is missing the evidence contract.")
    if contract is None:
        return None
    if not isinstance(contract, dict):
        raise ValueError("Synthesis evidence contract must be an object.")

    status = contract.get("status")
    expected_fields = {
        "contract_version",
        "prompt_version",
        "status",
        "prompt_sha256",
        "requests",
        "candidate_lineage",
    }
    if status == "legacy_response_reviewed":
        expected_fields |= {
            "recovery_receipt_sha256",
            "recovery_receipt_filename",
            "recovery_result_sha256",
            "recovery_candidates_sha256",
            "recovery_sources_sha256",
            "legacy_run_id",
            "legacy_run_prompt_sha256",
            "legacy_prompt_sha256",
            "legacy_request_sha256",
            "legacy_response_sha256",
        }
    from scripts.auto_extract_knowledge import _FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT
    expected_current_prompt_sha256 = hashlib.sha256(
        _FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT.encode("utf-8")
    ).hexdigest()
    if (
        set(contract) != expected_fields
        or type(contract.get("contract_version")) is not int
        or contract["contract_version"] != SYNTHESIS_EVIDENCE_CONTRACT_VERSION
        or contract.get("prompt_version") != SYNTHESIS_PROMPT_VERSION
        or status not in {
            "provider_v2",
            "not_required_single_batch",
            "legacy_response_reviewed",
        }
        or not isinstance(contract.get("prompt_sha256"), str)
        or _SHA256.fullmatch(contract["prompt_sha256"]) is None
        or contract["prompt_sha256"] != expected_current_prompt_sha256
        or not isinstance(contract.get("requests"), list)
        or not isinstance(contract.get("candidate_lineage"), list)
        or not contract["candidate_lineage"]
    ):
        raise ValueError("Synthesis evidence contract is malformed.")

    def validate_lineage_rows(rows):
        indexed = {}
        for item in rows:
            if (
                not isinstance(item, dict)
                or set(item)
                != {
                    "candidate_id",
                    "input_candidate_ids",
                    "source_candidate_ids",
                    "evidence_ids",
                }
            ):
                raise ValueError("Synthesis candidate lineage is malformed.")
            candidate_id = item["candidate_id"]
            parents = item["input_candidate_ids"]
            sources = item["source_candidate_ids"]
            evidence = item["evidence_ids"]
            if (
                not isinstance(candidate_id, str)
                or _CANDIDATE_ID.fullmatch(candidate_id) is None
                or candidate_id in indexed
                or not isinstance(parents, list)
                or any(
                    not isinstance(value, str)
                    or _CANDIDATE_ID.fullmatch(value) is None
                    for value in parents
                )
                or len(set(parents)) != len(parents)
                or not isinstance(sources, list)
                or not sources
                or any(
                    not isinstance(value, str)
                    or _CANDIDATE_ID.fullmatch(value) is None
                    for value in sources
                )
                or sources != sorted(set(sources))
                or not isinstance(evidence, list)
                or not evidence
                or any(
                    not isinstance(value, str)
                    or _SOURCE_ID.fullmatch(value) is None
                    for value in evidence
                )
                or len(set(evidence)) != len(evidence)
            ):
                raise ValueError("Synthesis candidate lineage fields are invalid.")
            indexed[candidate_id] = item
        return indexed

    declared_lineage = validate_lineage_rows(contract["candidate_lineage"])
    batch_candidates = provenance.get("batch_candidate_evidence")
    if not isinstance(batch_candidates, list) or not batch_candidates:
        raise ValueError("Synthesis evidence contract has no batch candidate inputs.")
    base_candidates = {}
    for item in batch_candidates:
        if (
            not isinstance(item, dict)
            or set(item) != {"candidate_id", "evidence_ids"}
            or not isinstance(item.get("candidate_id"), str)
            or _CANDIDATE_ID.fullmatch(item["candidate_id"]) is None
            or item["candidate_id"] in base_candidates
            or not isinstance(item.get("evidence_ids"), list)
            or not item["evidence_ids"]
            or any(
                not isinstance(value, str) or _SOURCE_ID.fullmatch(value) is None
                for value in item["evidence_ids"]
            )
            or len(set(item["evidence_ids"])) != len(item["evidence_ids"])
        ):
            raise ValueError("Batch candidate evidence is malformed.")
        base_candidates[item["candidate_id"]] = {
            "source_candidate_ids": [item["candidate_id"]],
            "evidence_ids": set(item["evidence_ids"]),
        }

    if status == "not_required_single_batch":
        if (
            synthesis_status != "not_required_single_batch"
            or contract["requests"]
            or token_budget.get("synthesis_rounds") != []
            or set(declared_lineage) != set(base_candidates)
        ):
            raise ValueError("Single-batch synthesis contract does not match provenance.")
        for candidate_id, item in declared_lineage.items():
            if (
                item["input_candidate_ids"]
                or item["source_candidate_ids"] != [candidate_id]
                or set(item["evidence_ids"])
                != base_candidates[candidate_id]["evidence_ids"]
            ):
                raise ValueError("Single-batch candidate lineage is inconsistent.")
        return contract

    requests = contract["requests"]
    rounds = token_budget.get("synthesis_rounds")
    if not isinstance(rounds, list) or not rounds:
        raise ValueError("Synthesis evidence contract has no request rounds.")
    if status == "provider_v2":
        if synthesis_status != "completed":
            raise ValueError("Provider synthesis contract status is inconsistent.")
        known = base_candidates
        flattened_requests = []
        final_round_lineage = []
        for round_record in rounds:
            if not isinstance(round_record, dict) or not isinstance(
                round_record.get("batches"), list
            ):
                raise ValueError("Synthesis round provenance is malformed.")
            next_known = {}
            for batch in round_record["batches"]:
                if (
                    not isinstance(batch, dict)
                    or batch.get("synthesis_evidence_contract_version")
                    != SYNTHESIS_EVIDENCE_CONTRACT_VERSION
                    or batch.get("synthesis_prompt_version") != SYNTHESIS_PROMPT_VERSION
                    or not isinstance(batch.get("request_id"), str)
                    or not isinstance(batch.get("request_sha256"), str)
                    or _SHA256.fullmatch(batch["request_sha256"]) is None
                    or not isinstance(batch.get("response_sha256"), str)
                    or _SHA256.fullmatch(batch["response_sha256"]) is None
                    or not isinstance(batch.get("input_candidate_ids"), list)
                    or not batch["input_candidate_ids"]
                    or len(set(batch["input_candidate_ids"]))
                    != len(batch["input_candidate_ids"])
                ):
                    raise ValueError("Synthesis request provenance is malformed.")
                inputs = batch["input_candidate_ids"]
                if any(value not in known for value in inputs):
                    raise ValueError("Synthesis round cites an unknown input candidate.")
                rows = batch.get("output_candidate_lineage")
                if not isinstance(rows, list) or not rows:
                    raise ValueError("Synthesis round is missing candidate lineage.")
                row_index = validate_lineage_rows(rows)
                if (
                    list(row_index) != batch.get("output_candidate_ids")
                    or set(row_index) & set(next_known)
                ):
                    raise ValueError("Synthesis output candidate IDs are inconsistent.")
                for candidate_id, item in row_index.items():
                    parents = item["input_candidate_ids"]
                    evidence = set(item["evidence_ids"])
                    if not parents or any(parent not in inputs for parent in parents):
                        raise ValueError("Synthesis output has invalid parent candidates.")
                    parent_evidence = [known[parent]["evidence_ids"] for parent in parents]
                    if (
                        not evidence.issubset(set().union(*parent_evidence))
                        or any(not evidence.intersection(ids) for ids in parent_evidence)
                    ):
                        raise ValueError("Synthesis output evidence exceeds its parents.")
                    expected_sources = sorted(
                        {
                            source_id
                            for parent in parents
                            for source_id in known[parent]["source_candidate_ids"]
                        }
                    )
                    if item["source_candidate_ids"] != expected_sources:
                        raise ValueError("Synthesis source-candidate lineage is inconsistent.")
                    next_known[candidate_id] = {
                        "source_candidate_ids": expected_sources,
                        "evidence_ids": evidence,
                    }
                flattened_requests.append(
                    {
                        "request_id": batch["request_id"],
                        "request_sha256": batch["request_sha256"],
                        "response_sha256": batch["response_sha256"],
                        "contract_version": batch[
                            "synthesis_evidence_contract_version"
                        ],
                        "prompt_version": batch["synthesis_prompt_version"],
                    }
                )
            if (
                round_record.get("input_candidate_count") != len(known)
                or round_record.get("output_candidate_count") != len(next_known)
            ):
                raise ValueError("Synthesis round candidate counts are inconsistent.")
            known = next_known
            final_round_lineage = [
                row
                for batch in round_record["batches"]
                for row in batch["output_candidate_lineage"]
            ]
        if (
            requests != flattened_requests
            or list(declared_lineage.values()) != final_round_lineage
        ):
            raise ValueError("Synthesis contract does not match request lineage.")
        return contract

    if status == "legacy_response_reviewed":
        if synthesis_status != "completed" or len(requests) != 1:
            raise ValueError("Legacy synthesis recovery request binding is invalid.")
        request = requests[0]
        legacy_rounds = token_budget.get("synthesis_rounds")
        if not isinstance(legacy_rounds, list) or len(legacy_rounds) != 1:
            raise ValueError("Legacy synthesis recovery requires one recorded batch.")
        round_record = legacy_rounds[0]
        if (
            not isinstance(round_record, dict)
            or set(round_record)
            != {
                "round",
                "input_candidate_count",
                "output_candidate_count",
                "provider_call_count",
                "batches",
            }
            or round_record.get("round") != 1
            or not isinstance(round_record.get("batches"), list)
            or len(round_record["batches"]) != 1
        ):
            raise ValueError("Legacy synthesis round provenance is malformed.")
        batch = round_record["batches"][0]
        expected_batch_fields = {
            "batch_id",
            "request_id",
            "supersedes_request_id",
            "request_sha256",
            "response_sha256",
            "synthesis_evidence_contract_version",
            "synthesis_prompt_version",
            "input_candidate_ids",
            "output_candidate_ids",
            "output_candidate_lineage",
            "estimated_input_tokens",
            "reported_prompt_tokens",
            "user_message_characters",
            "user_message_sha256",
        }
        request_id = request.get("request_id") if isinstance(request, dict) else None
        retry_match = (
            re.fullmatch(r"synthesis-R001B0001-retry-([0-9]{4})", request_id)
            if isinstance(request_id, str)
            else None
        )
        expected_supersedes = (
            "synthesis-R001B0001"
            if retry_match is not None and int(retry_match.group(1)) == 1
            else (
                f"synthesis-R001B0001-retry-{int(retry_match.group(1)) - 1:04d}"
                if retry_match is not None
                else None
            )
        )
        from scripts.auto_extract_knowledge import (
            _FULL_BOOK_SYSTEM_PROMPT,
            _LEGACY_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT,
        )
        expected_legacy_run_prompt_sha256 = hashlib.sha256(
            (
                _FULL_BOOK_SYSTEM_PROMPT
                + _LEGACY_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT
            ).encode("utf-8")
        ).hexdigest()
        expected_legacy_prompt_sha256 = hashlib.sha256(
            _LEGACY_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT.encode("utf-8")
        ).hexdigest()
        if (
            not isinstance(request, dict)
            or set(request)
            != {
                "request_id",
                "request_sha256",
                "response_sha256",
                "contract_version",
                "prompt_version",
            }
            or type(request.get("contract_version")) is not int
            or request.get("contract_version") != 1
            or request.get("prompt_version") != "candidate-lineage-v1"
            or request.get("request_sha256") != contract["legacy_request_sha256"]
            or request.get("response_sha256") != contract["legacy_response_sha256"]
            or not isinstance(request_id, str)
            or re.fullmatch(
                r"synthesis-R001B0001(?:-retry-[0-9]{4})?",
                request_id,
            )
            is None
            or (
                request_id != "synthesis-R001B0001"
                and int(request_id.rsplit("-", 1)[1]) < 1
            )
            or not isinstance(batch, dict)
            or set(batch) != expected_batch_fields
            or batch.get("batch_id") != "R001B0001"
            or batch.get("request_id") != request_id
            or batch.get("supersedes_request_id") != expected_supersedes
            or batch.get("request_sha256") != contract["legacy_request_sha256"]
            or batch.get("response_sha256") != contract["legacy_response_sha256"]
            or batch.get("synthesis_evidence_contract_version") != 1
            or batch.get("synthesis_prompt_version") != request.get("prompt_version")
            or batch.get("synthesis_prompt_version") != "candidate-lineage-v1"
            or not isinstance(contract.get("recovery_receipt_sha256"), str)
            or _SHA256.fullmatch(contract["recovery_receipt_sha256"]) is None
            or not isinstance(contract.get("recovery_result_sha256"), str)
            or _SHA256.fullmatch(contract["recovery_result_sha256"]) is None
            or not isinstance(contract.get("recovery_candidates_sha256"), str)
            or _SHA256.fullmatch(contract["recovery_candidates_sha256"]) is None
            or not isinstance(contract.get("recovery_sources_sha256"), str)
            or _SHA256.fullmatch(contract["recovery_sources_sha256"]) is None
            or not isinstance(contract.get("legacy_prompt_sha256"), str)
            or _SHA256.fullmatch(contract["legacy_prompt_sha256"]) is None
            or contract["legacy_prompt_sha256"]
            != expected_legacy_prompt_sha256
            or not isinstance(contract.get("legacy_run_prompt_sha256"), str)
            or _SHA256.fullmatch(contract["legacy_run_prompt_sha256"]) is None
            or contract["legacy_run_prompt_sha256"]
            != expected_legacy_run_prompt_sha256
            or not isinstance(contract.get("recovery_receipt_filename"), str)
            or re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\.json",
                contract["recovery_receipt_filename"],
            )
            is None
            or not isinstance(contract.get("legacy_run_id"), str)
            or not contract["legacy_run_id"]
            or len(contract["legacy_run_id"]) > 160
            or not isinstance(contract.get("legacy_request_sha256"), str)
            or _SHA256.fullmatch(contract["legacy_request_sha256"]) is None
            or not isinstance(contract.get("legacy_response_sha256"), str)
            or _SHA256.fullmatch(contract["legacy_response_sha256"]) is None
            or not declared_lineage
        ):
            raise ValueError("Legacy synthesis recovery binding is malformed.")
        input_candidate_ids = batch.get("input_candidate_ids")
        output_candidate_ids = batch.get("output_candidate_ids")
        rows = batch.get("output_candidate_lineage")
        row_index = validate_lineage_rows(rows) if isinstance(rows, list) else {}
        if (
            not isinstance(input_candidate_ids, list)
            or input_candidate_ids != list(base_candidates)
            or not isinstance(output_candidate_ids, list)
            or not isinstance(rows, list)
            or not rows
            or batch["batch_id"] != "R001B0001"
            or batch["synthesis_evidence_contract_version"] != 1
            or type(batch.get("estimated_input_tokens")) is not int
            or batch["estimated_input_tokens"] < 0
            or (
                batch.get("reported_prompt_tokens") is not None
                and (
                    type(batch["reported_prompt_tokens"]) is not int
                    or batch["reported_prompt_tokens"] < 0
                )
            )
            or type(batch.get("user_message_characters")) is not int
            or batch["user_message_characters"] < 0
            or not isinstance(batch.get("user_message_sha256"), str)
            or _SHA256.fullmatch(batch["user_message_sha256"]) is None
            or round_record.get("input_candidate_count") != len(base_candidates)
            or round_record.get("output_candidate_count") != len(rows)
            or round_record.get("provider_call_count") != 1
            or token_budget.get("synthesis_provider_call_count") != 1
            or batch.get("request_id") != request_id
            or batch.get("request_sha256") != request.get("request_sha256")
            or batch.get("response_sha256") != request.get("response_sha256")
            or output_candidate_ids != list(row_index)
        ):
            raise ValueError("Legacy synthesis batch provenance is inconsistent.")

        if list(row_index.values()) != list(declared_lineage.values()):
            raise ValueError("Legacy synthesis output lineage does not match provenance.")
        for candidate_id, item in row_index.items():
            parents = item["input_candidate_ids"]
            evidence = set(item["evidence_ids"])
            if (
                not parents
                or any(parent not in base_candidates for parent in parents)
                or item["source_candidate_ids"] != sorted(set(parents))
            ):
                raise ValueError("Legacy synthesis output parent lineage is invalid.")
            parent_evidence = [base_candidates[parent]["evidence_ids"] for parent in parents]
            if (
                not evidence.issubset(set().union(*parent_evidence))
                or any(not evidence.intersection(ids) for ids in parent_evidence)
            ):
                raise ValueError("Legacy synthesis output evidence exceeds its parents.")
        return contract

    raise ValueError("Unsupported synthesis evidence contract status.")


def verify_synthesis_recovery_receipt(knowledge_root, provenance):
    """Verify the local reviewed receipt file for a recovered legacy response."""
    contract = validate_synthesis_evidence_contract(provenance)
    if contract is None or contract.get("status") != "legacy_response_reviewed":
        return None
    from knowledge_evidence_diagnostics import (
        _EXCLUDE_REASONS,
        _MAP_REASONS,
    )
    from utils import open_regular_file, resolve_child_path

    path = resolve_child_path(
        str(knowledge_root),
        contract["recovery_receipt_filename"],
    )
    with open_regular_file(path, binary=True) as stream:
        raw = stream.read(16 * 1024 * 1024 + 1)
    if (
        len(raw) > 16 * 1024 * 1024
        or hashlib.sha256(raw).hexdigest()
        != contract["recovery_receipt_sha256"]
    ):
        raise ValueError("Legacy synthesis recovery receipt hash does not match.")
    try:
        receipt = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_json_keys,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError("Legacy synthesis recovery receipt is invalid.") from exc
    request = contract["requests"][0]
    binding = receipt.get("binding") if isinstance(receipt, dict) else None
    reviewer = receipt.get("reviewer") if isinstance(receipt, dict) else None
    if (
        not isinstance(receipt, dict)
        or set(receipt)
        != {
            "schema_version",
            "status",
            "contract_version",
            "legacy_prompt_version",
            "legacy_run_prompt_sha256",
            "legacy_prompt_sha256",
            "binding",
            "reviewer",
            "reviewed_at_utc",
            "item_decisions",
            "missing_glossary_decisions",
            "finding_counts",
        }
        or type(receipt.get("schema_version")) is not int
        or receipt.get("schema_version") != 3
        or receipt.get("status") != "approved"
        or receipt.get("contract_version") != SYNTHESIS_EVIDENCE_CONTRACT_VERSION
        or not isinstance(binding, dict)
        or set(binding)
        != {
            "run_id",
            "request_id",
            "request_sha256",
            "response_sha256",
            "result_sha256",
            "candidates_sha256",
            "sources_sha256",
        }
        or binding.get("run_id") != contract["legacy_run_id"]
        or binding.get("request_id") != request.get("request_id")
        or binding.get("request_sha256") != contract["legacy_request_sha256"]
        or binding.get("response_sha256") != contract["legacy_response_sha256"]
        or binding.get("result_sha256") != contract["recovery_result_sha256"]
        or binding.get("candidates_sha256")
        != contract["recovery_candidates_sha256"]
        or binding.get("sources_sha256") != contract["recovery_sources_sha256"]
        or receipt.get("legacy_run_prompt_sha256")
        != contract["legacy_run_prompt_sha256"]
        or receipt.get("legacy_prompt_sha256")
        != contract["legacy_prompt_sha256"]
        or receipt.get("legacy_prompt_version") != request.get("prompt_version")
        or receipt.get("contract_version") != SYNTHESIS_EVIDENCE_CONTRACT_VERSION
        or not isinstance(reviewer, dict)
        or set(reviewer) != {"reviewer_id", "review_id"}
        or any(
            not isinstance(reviewer.get(field), str)
            or _REVIEWER_ID.fullmatch(reviewer[field]) is None
            for field in ("reviewer_id", "review_id")
        )
        or not isinstance(receipt.get("reviewed_at_utc"), str)
        or not isinstance(receipt.get("item_decisions"), list)
        or not isinstance(receipt.get("missing_glossary_decisions"), list)
        or not isinstance(receipt.get("finding_counts"), dict)
    ):
        raise ValueError("Legacy synthesis recovery receipt binding is invalid.")

    try:
        reviewed_at = datetime.fromisoformat(
            receipt["reviewed_at_utc"].replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise ValueError("Legacy synthesis receipt timestamp is invalid.") from exc
    if reviewed_at.tzinfo is None or reviewed_at.utcoffset() != timedelta(0):
        raise ValueError("Legacy synthesis receipt timestamp must be UTC.")

    candidate_list = provenance.get("batch_candidate_evidence")
    if not isinstance(candidate_list, list):
        raise ValueError("Legacy synthesis receipt has no source candidates.")
    source_evidence_by_candidate = {}
    for row in candidate_list:
        if (
            not isinstance(row, dict)
            or set(row) != {"candidate_id", "evidence_ids"}
            or not isinstance(row.get("candidate_id"), str)
            or not isinstance(row.get("evidence_ids"), list)
            or not row["evidence_ids"]
            or any(
                not isinstance(source_id, str)
                or _SOURCE_ID.fullmatch(source_id) is None
                for source_id in row["evidence_ids"]
            )
            or len(set(row["evidence_ids"])) != len(row["evidence_ids"])
            or row["candidate_id"] in source_evidence_by_candidate
        ):
            raise ValueError("Legacy synthesis source candidate IDs are invalid.")
        source_evidence_by_candidate[row["candidate_id"]] = set(
            row["evidence_ids"]
        )
    candidate_ids = set(source_evidence_by_candidate)
    if len(candidate_ids) != len(candidate_list):
        raise ValueError("Legacy synthesis source candidate IDs are invalid.")
    item_decisions = receipt["item_decisions"]
    if not item_decisions:
        raise ValueError("Legacy synthesis receipt has no item decisions.")
    field_order = {
        field: index
        for index, field in enumerate(("glossary", *_CLAIM_FIELDS))
    }
    decision_fields = [
        item.get("field") if isinstance(item, dict) else None
        for item in item_decisions
    ]
    if (
        any(
            not isinstance(field, str) or field not in field_order
            for field in decision_fields
        )
        or [field_order[field] for field in decision_fields]
        != sorted(field_order[field] for field in decision_fields)
    ):
        raise ValueError("Legacy synthesis receipt item order is invalid.")
    for decision in item_decisions:
        if (
            not isinstance(decision, dict)
            or set(decision)
            != {
                "field",
                "index",
                "item_sha256",
                "issue_codes",
                "proposed_evidence_ids",
                "eligible_candidate_ids",
                "suggested_candidate_ids",
                "decision",
                "candidate_ids",
                "evidence_ids",
                "rationale_code",
                "rationale",
            }
            or not isinstance(decision.get("field"), str)
            or decision.get("field") not in {"glossary", *_CLAIM_FIELDS}
            or type(decision.get("index")) is not int
            or decision["index"] < 0
            or not isinstance(decision.get("item_sha256"), str)
            or _SHA256.fullmatch(decision["item_sha256"]) is None
            or not isinstance(decision.get("issue_codes"), list)
            or any(
                not isinstance(issue, str) or issue not in _RECEIPT_ISSUES
                for issue in decision["issue_codes"]
            )
            or len(set(decision["issue_codes"])) != len(decision["issue_codes"])
            or not isinstance(decision.get("proposed_evidence_ids"), list)
            or any(
                not isinstance(source_id, str)
                or _SOURCE_ID.fullmatch(source_id) is None
                for source_id in decision["proposed_evidence_ids"]
            )
            or len(set(decision["proposed_evidence_ids"]))
            != len(decision["proposed_evidence_ids"])
            or not isinstance(decision.get("eligible_candidate_ids"), list)
            or any(
                not isinstance(candidate, str)
                or _CANDIDATE_ID.fullmatch(candidate) is None
                for candidate in decision["eligible_candidate_ids"]
            )
            or len(set(decision["eligible_candidate_ids"]))
            != len(decision["eligible_candidate_ids"])
            or not isinstance(decision.get("suggested_candidate_ids"), list)
            or any(
                not isinstance(candidate, str)
                or _CANDIDATE_ID.fullmatch(candidate) is None
                for candidate in decision["suggested_candidate_ids"]
            )
            or len(set(decision["suggested_candidate_ids"]))
            != len(decision["suggested_candidate_ids"])
            or not set(decision["suggested_candidate_ids"]).issubset(
                decision["eligible_candidate_ids"]
            )
            or any(
                candidate not in candidate_ids
                for candidate in decision["eligible_candidate_ids"]
            )
            or not isinstance(decision.get("candidate_ids"), list)
            or any(
                not isinstance(candidate, str)
                or _CANDIDATE_ID.fullmatch(candidate) is None
                for candidate in decision["candidate_ids"]
            )
            or len(set(decision["candidate_ids"]))
            != len(decision["candidate_ids"])
            or not isinstance(decision.get("evidence_ids"), list)
            or any(
                not isinstance(source_id, str)
                or _SOURCE_ID.fullmatch(source_id) is None
                for source_id in decision["evidence_ids"]
            )
            or len(set(decision["evidence_ids"]))
            != len(decision["evidence_ids"])
            or not isinstance(decision.get("rationale"), str)
            or not decision["rationale"].strip()
            or len(decision["rationale"]) > 2000
        ):
            raise ValueError("Legacy synthesis receipt item decision is invalid.")
        if any(
            _CANDIDATE_ID.fullmatch(candidate_id) is None
            for candidate_id in decision["eligible_candidate_ids"]
        ):
            raise ValueError("Legacy synthesis receipt candidate ID is invalid.")
        expected_candidate_pattern = (
            _GLOSSARY_CANDIDATE_ID
            if decision["field"] == "glossary"
            else re.compile(
                r"B[0-9]{4}-"
                + _CLAIM_FIELDS[decision["field"]]
                + r"-[0-9]{4}\Z"
            )
        )
        if any(
            expected_candidate_pattern.fullmatch(candidate_id) is None
            for candidate_id in decision["eligible_candidate_ids"]
        ):
            raise ValueError("Legacy synthesis receipt candidate category is invalid.")
        exact_suggestions = [
            candidate_id
            for candidate_id in decision["eligible_candidate_ids"]
            if decision["proposed_evidence_ids"]
            and set(decision["proposed_evidence_ids"]).issubset(
                source_evidence_by_candidate[candidate_id]
            )
        ]
        expected_suggestions = exact_suggestions if len(exact_suggestions) == 1 else []
        if (
            decision["suggested_candidate_ids"]
            and decision["suggested_candidate_ids"] != expected_suggestions
        ):
            raise ValueError("Legacy synthesis receipt suggestion is inconsistent.")
        if decision["decision"] == "map":
            if (
                not isinstance(decision.get("rationale_code"), str)
                or decision["rationale_code"] not in _MAP_REASONS
                or not decision["candidate_ids"]
                or not set(decision["candidate_ids"]).issubset(
                    decision["eligible_candidate_ids"]
                )
                or not decision["evidence_ids"]
            ):
                raise ValueError("Legacy synthesis receipt mapping is invalid.")
            selected_evidence = [
                source_evidence_by_candidate[candidate_id]
                for candidate_id in decision["candidate_ids"]
            ]
            if (
                not set(decision["evidence_ids"]).issubset(
                    set().union(*selected_evidence)
                )
                or any(
                    not set(decision["evidence_ids"]).intersection(evidence)
                    for evidence in selected_evidence
                )
            ):
                raise ValueError(
                    "Legacy synthesis receipt evidence is outside candidates."
                )
        elif decision["decision"] == "exclude":
            if (
                not isinstance(decision.get("rationale_code"), str)
                or decision["rationale_code"] not in _EXCLUDE_REASONS
                or decision["candidate_ids"]
                or decision["evidence_ids"]
            ):
                raise ValueError("Legacy synthesis receipt exclusion is invalid.")
        else:
            raise ValueError("Approved legacy synthesis receipt has unresolved items.")

    item_counts = {field: 0 for field in ("glossary", *_CLAIM_FIELDS)}
    mapped_lineage = {field: [] for field in ("glossary", *_CLAIM_FIELDS)}
    for decision in item_decisions:
        field = decision["field"]
        if decision["index"] != item_counts[field]:
            raise ValueError("Legacy synthesis receipt item indexes are invalid.")
        item_counts[field] += 1
        if decision["decision"] == "map":
            mapped_lineage[field].append(
                {
                    "input_candidate_ids": decision["candidate_ids"],
                    "source_candidate_ids": sorted(
                        set(decision["candidate_ids"])
                    ),
                    "evidence_ids": sorted(decision["evidence_ids"]),
                }
            )

    missing_decisions = receipt["missing_glossary_decisions"]
    missing_hashes = set()
    restored_glossary_lineage = []
    for decision in missing_decisions:
        if (
            not isinstance(decision, dict)
            or set(decision)
            != {
                "source_term_sha256",
                "eligible_candidate_ids",
                "decision",
                "candidate_id",
                "evidence_ids",
                "rationale_code",
                "rationale",
            }
            or not isinstance(decision.get("source_term_sha256"), str)
            or _SHA256.fullmatch(decision["source_term_sha256"]) is None
            or not isinstance(decision.get("eligible_candidate_ids"), list)
            or any(
                not isinstance(candidate, str)
                or _CANDIDATE_ID.fullmatch(candidate) is None
                for candidate in decision["eligible_candidate_ids"]
            )
            or len(set(decision["eligible_candidate_ids"]))
            != len(decision["eligible_candidate_ids"])
            or any(
                candidate not in candidate_ids
                for candidate in decision["eligible_candidate_ids"]
            )
            or any(
                _GLOSSARY_CANDIDATE_ID.fullmatch(candidate) is None
                for candidate in decision["eligible_candidate_ids"]
            )
            or not isinstance(decision.get("evidence_ids"), list)
            or any(
                not isinstance(source_id, str)
                or _SOURCE_ID.fullmatch(source_id) is None
                for source_id in decision["evidence_ids"]
            )
            or len(set(decision["evidence_ids"]))
            != len(decision["evidence_ids"])
            or not isinstance(decision.get("candidate_id"), str)
            or not isinstance(decision.get("rationale"), str)
            or not decision["rationale"].strip()
            or len(decision["rationale"]) > 2000
        ):
            raise ValueError("Legacy synthesis glossary decision is invalid.")
        if decision["source_term_sha256"] in missing_hashes:
            raise ValueError("Legacy synthesis glossary decisions are duplicated.")
        missing_hashes.add(decision["source_term_sha256"])
        if decision["decision"] == "restore_candidate":
            if (
                not isinstance(decision.get("rationale_code"), str)
                or decision["rationale_code"] not in _MAP_REASONS
                or decision.get("candidate_id")
                not in decision["eligible_candidate_ids"]
                or not decision["evidence_ids"]
            ):
                raise ValueError("Legacy synthesis glossary restoration is invalid.")
            if any(
                source_id
                not in source_evidence_by_candidate[decision["candidate_id"]]
                for source_id in decision["evidence_ids"]
            ):
                raise ValueError("Restored glossary evidence is outside its candidate.")
            restored_glossary_lineage.append(
                {
                    "input_candidate_ids": [decision["candidate_id"]],
                    "source_candidate_ids": [decision["candidate_id"]],
                    "evidence_ids": decision["evidence_ids"],
                }
            )
        elif decision["decision"] == "exclude":
            if (
                not isinstance(decision.get("rationale_code"), str)
                or decision["rationale_code"] not in _EXCLUDE_REASONS
                or decision.get("candidate_id") != ""
                or decision["evidence_ids"]
            ):
                raise ValueError("Legacy synthesis glossary exclusion is invalid.")
        else:
            raise ValueError("Approved legacy synthesis receipt has unresolved terms.")

    if any(
        not isinstance(issue, str)
        or issue not in _RECEIPT_ISSUES
        or type(count) is not int
        or count < 0
        for issue, count in receipt["finding_counts"].items()
    ):
        raise ValueError("Legacy synthesis receipt findings are invalid.")
    expected_finding_counts = {}
    for decision in item_decisions:
        for issue in decision["issue_codes"]:
            expected_finding_counts[issue] = (
                expected_finding_counts.get(issue, 0) + 1
            )
    if receipt["finding_counts"] != expected_finding_counts:
        raise ValueError("Legacy synthesis receipt finding counts are inconsistent.")

    expected_lineage = []
    glossary_lineage = (
        mapped_lineage["glossary"] + restored_glossary_lineage
    )
    for index, row in enumerate(glossary_lineage, start=1):
        expected_lineage.append(
            {
                "candidate_id": f"R001B0001-glossary-{index:04d}",
                **row,
            }
        )
    for field, category in _CLAIM_FIELDS.items():
        for index, row in enumerate(mapped_lineage[field], start=1):
            expected_lineage.append(
                {
                    "candidate_id": f"R001B0001-{category}-{index:04d}",
                    **row,
                }
            )
    if contract["candidate_lineage"] != expected_lineage:
        raise ValueError(
            "Legacy synthesis receipt does not match recovered candidate lineage."
        )
    return {
        "filename": contract["recovery_receipt_filename"],
        "sha256": contract["recovery_receipt_sha256"],
    }
