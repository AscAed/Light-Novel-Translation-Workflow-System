"""Non-mutating diagnostics for full-book synthesis evidence.

This module does not approve repairs, access credentials, or call a provider.
"""

import hashlib
import json
import re
from copy import deepcopy
from datetime import datetime, timedelta


_CATEGORIES = {
    "summary_claims": "summary",
    "worldbuilding_claims": "worldbuilding",
    "narrative_voice_claims": "narrative_voice",
}
_MAP_REASONS = {
    "candidate_mapping_confirmed",
    "evidence_scope_confirmed",
    "semantic_support_confirmed",
}
_EXCLUDE_REASONS = {
    "not_supported_by_candidate",
    "out_of_scope",
    "duplicate_or_redundant",
    "term_not_required",
}
_ESCALATE_REASONS = {
    "ambiguous_candidates",
    "evidence_mapping_uncertain",
    "semantic_review_required",
}
_MAX_REVIEW_RATIONALE_CHARS = 2000
_SOURCE_ID = re.compile(r"C[0-9]{4}P[0-9]{5}\Z")


def _digest(value):
    serialized = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def diagnose_synthesis_evidence(
    result,
    candidates,
    paragraph_by_id,
    *,
    require_candidate_mapping=False,
):
    """Return content-free diagnostics bound to the supplied in-memory inputs.

    Inputs must already have been verified against their source bundle and
    checkpoint lineage by the caller. This report alone is not an approval.
    """
    from scripts.auto_extract_knowledge import _validate_evidence_ids

    if not isinstance(result, dict) or not isinstance(candidates, list):
        raise ValueError("Invalid synthesis diagnostic input.")
    if not isinstance(paragraph_by_id, dict):
        raise ValueError("Invalid source paragraph index.")
    if not isinstance(require_candidate_mapping, bool):
        raise ValueError("Candidate-mapping diagnostic option must be boolean.")
    expected = {"glossary", *_CATEGORIES}
    if set(result) != expected or any(
        not isinstance(result[field], list) for field in expected
    ):
        raise ValueError("Invalid synthesis diagnostic response shape.")
    if any(
        not isinstance(candidate, dict)
        or not isinstance(candidate.get("evidence_ids"), list)
        or not isinstance(candidate.get("candidate_id"), str)
        or not candidate["candidate_id"]
        or not candidate["evidence_ids"]
        or any(not isinstance(value, str) for value in candidate["evidence_ids"])
        or len(set(candidate["evidence_ids"])) != len(candidate["evidence_ids"])
        for candidate in candidates
    ):
        raise ValueError("Invalid synthesis diagnostic candidate input.")
    if len({candidate["candidate_id"] for candidate in candidates}) != len(candidates):
        raise ValueError("Synthesis diagnostic candidate IDs must be unique.")

    allowed = {
        source_id for candidate in candidates
        for source_id in candidate["evidence_ids"]
    }
    input_terms_for_candidates = {
        candidate.get("src")
        for candidate in candidates
        if candidate.get("kind") == "glossary"
        and isinstance(candidate.get("src"), str)
    }
    source_snapshot = []
    for source_id, paragraph in sorted(paragraph_by_id.items()):
        if not isinstance(source_id, str) or not isinstance(paragraph.text, str):
            raise ValueError("Invalid source paragraph.")
        source_snapshot.append({
            "source_id": source_id,
            "filename": paragraph.filename,
            "paragraph_index": paragraph.paragraph_index,
            "text_sha256": hashlib.sha256(paragraph.text.encode("utf-8")).hexdigest(),
        })

    findings = []
    for field in ("glossary", *_CATEGORIES):
        for index, item in enumerate(result[field]):
            if not isinstance(item, dict):
                findings.append({"field": field, "index": index, "issue": "invalid_item"})
                continue
            candidate_ids = item.get("candidate_ids")
            if require_candidate_mapping and (
                not isinstance(candidate_ids, list) or not candidate_ids
            ):
                findings.append(
                    {
                        "field": field,
                        "index": index,
                        "issue": "missing_candidate_mapping",
                    }
                )
            ids = item.get("evidence_ids")
            if not isinstance(ids, list) or not ids:
                findings.append({"field": field, "index": index, "issue": "missing_evidence"})
                continue
            try:
                rows = _validate_evidence_ids(ids, paragraph_by_id, "diagnostic evidence")
            except ValueError:
                findings.append({"field": field, "index": index, "issue": "invalid_or_missing_source"})
                continue
            normalized = [row["source_id"] for row in rows]
            if any(source_id not in allowed for source_id in normalized):
                findings.append({"field": field, "index": index, "issue": "outside_synthesis_input"})
                continue
            if field == "glossary":
                related = [
                    candidate for candidate in candidates
                    if candidate.get("kind") == "glossary"
                    and candidate.get("src") == item.get("src")
                    and candidate.get("dst") == item.get("dst")
                ]
            else:
                related = [
                    candidate for candidate in candidates
                    if candidate.get("kind") == "claim"
                    and candidate.get("category") == _CATEGORIES[field]
                ]
            related_ids = {
                source_id for candidate in related
                for source_id in candidate["evidence_ids"]
            }
            if not related or any(source_id not in related_ids for source_id in normalized):
                findings.append({"field": field, "index": index, "issue": "outside_related_candidates"})
            if field == "glossary" and item.get("src") not in input_terms_for_candidates:
                findings.append(
                    {
                        "field": field,
                        "index": index,
                        "issue": "outside_glossary_inputs",
                    }
                )

    input_terms = input_terms_for_candidates
    output_terms = {
        item.get("src") for item in result["glossary"]
        if isinstance(item, dict) and isinstance(item.get("src"), str)
    }
    return {
        "schema_version": 1,
        "result_sha256": _digest(result),
        "candidates_sha256": _digest(candidates),
        "sources_sha256": _digest(source_snapshot),
        "missing_glossary_term_count": len(input_terms - output_terms),
        "extra_glossary_term_count": len(output_terms - input_terms),
        "findings": findings,
    }


def create_legacy_synthesis_review_template(
    result,
    candidates,
    paragraph_by_id,
    *,
    run_id,
    request_id,
    request_sha256,
    response_sha256,
    legacy_run_prompt_sha256,
    legacy_prompt_sha256,
):
    """Create a content-minimal, hash-bound receipt for legacy response review."""
    from knowledge_contracts import SYNTHESIS_EVIDENCE_CONTRACT_VERSION

    report = diagnose_synthesis_evidence(
        result,
        candidates,
        paragraph_by_id,
        require_candidate_mapping=True,
    )
    for value, label in (
        (run_id, "run ID"),
        (request_id, "request ID"),
    ):
        if not isinstance(value, str) or not value or len(value) > 160:
            raise ValueError(f"Legacy recovery {label} is invalid.")
    for value, label in (
        (request_sha256, "request"),
        (response_sha256, "response"),
        (legacy_run_prompt_sha256, "legacy run prompt"),
        (legacy_prompt_sha256, "prompt"),
    ):
        if (
            not isinstance(value, str)
            or len(value) != 64
            or any(character not in "0123456789abcdef" for character in value)
        ):
            raise ValueError(f"Legacy recovery {label} digest is invalid.")

    findings_by_item = {}
    for finding in report["findings"]:
        findings_by_item.setdefault(
            (finding["field"], finding["index"]), []
        ).append(finding["issue"])
    candidate_ids = [
        candidate.get("candidate_id")
        for candidate in candidates
        if isinstance(candidate, dict)
    ]
    if (
        len(candidate_ids) != len(candidates)
        or any(not isinstance(value, str) or not value for value in candidate_ids)
        or len(set(candidate_ids)) != len(candidate_ids)
    ):
        raise ValueError("Legacy recovery candidate identifiers are invalid.")

    item_decisions = []
    for field in ("glossary", *_CATEGORIES):
        for index, item in enumerate(result[field]):
            eligible = []
            if isinstance(item, dict):
                for candidate in candidates:
                    if field == "glossary":
                        matches = (
                            candidate.get("kind") == "glossary"
                            and candidate.get("src") == item.get("src")
                            and candidate.get("dst") == item.get("dst")
                        )
                    else:
                        matches = (
                            candidate.get("kind") == "claim"
                            and candidate.get("category") == _CATEGORIES[field]
                        )
                    if matches:
                        eligible.append(candidate["candidate_id"])
            evidence_ids = item.get("evidence_ids") if isinstance(item, dict) else None
            evidence_set = (
                set(evidence_ids)
                if isinstance(evidence_ids, list)
                and all(isinstance(value, str) for value in evidence_ids)
                else set()
            )
            proposed_evidence_ids = (
                [
                    value
                    for value in evidence_ids
                    if isinstance(value, str)
                    and _SOURCE_ID.fullmatch(value)
                ]
                if isinstance(evidence_ids, list)
                else []
            )
            exact_suggestions = [
                candidate["candidate_id"]
                for candidate in candidates
                if candidate["candidate_id"] in eligible
                and evidence_set
                and evidence_set.issubset(set(candidate["evidence_ids"]))
            ]
            item_decisions.append(
                {
                    "field": field,
                    "index": index,
                    "item_sha256": _digest(item),
                    "issue_codes": sorted(
                        set(findings_by_item.get((field, index), []))
                    ),
                    "proposed_evidence_ids": proposed_evidence_ids,
                    "eligible_candidate_ids": sorted(eligible),
                    "suggested_candidate_ids": (
                        exact_suggestions if len(exact_suggestions) == 1 else []
                    ),
                    "decision": "pending",
                    "candidate_ids": [],
                    "evidence_ids": [],
                    "rationale_code": "",
                    "rationale": "",
                }
            )

    input_terms = {
        candidate["src"]
        for candidate in candidates
        if candidate.get("kind") == "glossary"
    }
    output_terms = {
        item["src"]
        for item in result["glossary"]
        if isinstance(item, dict)
        and isinstance(item.get("src"), str)
    }
    missing_glossary = [
        {
            "source_term_sha256": _digest(source),
            "eligible_candidate_ids": sorted(
                candidate["candidate_id"]
                for candidate in candidates
                if candidate.get("kind") == "glossary"
                and candidate.get("src") == source
            ),
            "decision": "pending",
            "candidate_id": "",
            "evidence_ids": [],
            "rationale_code": "",
            "rationale": "",
        }
        for source in sorted(input_terms - output_terms)
    ]
    return {
        "schema_version": 3,
        "status": "pending",
        "contract_version": SYNTHESIS_EVIDENCE_CONTRACT_VERSION,
        "legacy_prompt_version": "candidate-lineage-v1",
        "legacy_run_prompt_sha256": legacy_run_prompt_sha256,
        "legacy_prompt_sha256": legacy_prompt_sha256,
        "binding": {
            "run_id": run_id,
            "request_id": request_id,
            "request_sha256": request_sha256,
            "response_sha256": response_sha256,
            "result_sha256": report["result_sha256"],
            "candidates_sha256": report["candidates_sha256"],
            "sources_sha256": report["sources_sha256"],
        },
        "reviewer": {"reviewer_id": "", "review_id": ""},
        "reviewed_at_utc": "",
        "item_decisions": item_decisions,
        "missing_glossary_decisions": missing_glossary,
        "finding_counts": {
            issue: sum(row["issue"] == issue for row in report["findings"])
            for issue in sorted({row["issue"] for row in report["findings"]})
        },
    }


def apply_legacy_synthesis_review(
    result,
    candidates,
    paragraph_by_id,
    receipt,
    *,
    run_id,
    request_id,
    request_sha256,
    response_sha256,
    legacy_run_prompt_sha256,
    legacy_prompt_sha256,
    synthesis_batch_id,
):
    """Apply explicit local decisions and return a v2-shaped reviewed result."""
    from knowledge_evidence_scope import validate_synthesis_scope
    from scripts.auto_extract_knowledge import _validate_evidence_ids

    template = create_legacy_synthesis_review_template(
        result,
        candidates,
        paragraph_by_id,
        run_id=run_id,
        request_id=request_id,
        request_sha256=request_sha256,
        response_sha256=response_sha256,
        legacy_run_prompt_sha256=legacy_run_prompt_sha256,
        legacy_prompt_sha256=legacy_prompt_sha256,
    )
    expected_fields = set(template)
    if not isinstance(receipt, dict) or set(receipt) != expected_fields:
        raise ValueError("Legacy synthesis recovery receipt is malformed.")
    comparable_template = {
        key: template[key]
        for key in (
            "schema_version",
            "contract_version",
            "legacy_prompt_version",
            "legacy_run_prompt_sha256",
            "legacy_prompt_sha256",
            "binding",
        )
    }
    comparable_receipt = {
        key: receipt.get(key)
        for key in comparable_template
    }
    if comparable_receipt != comparable_template:
        raise ValueError("Legacy synthesis recovery receipt is stale.")
    if receipt.get("status") != "approved":
        raise ValueError("Legacy synthesis recovery receipt is not approved.")
    reviewer = receipt.get("reviewer")
    if (
        not isinstance(reviewer, dict)
        or set(reviewer) != {"reviewer_id", "review_id"}
        or any(
            not isinstance(reviewer.get(field), str)
            or not reviewer[field].strip()
            or len(reviewer[field]) > 256
            for field in ("reviewer_id", "review_id")
        )
    ):
        raise ValueError("Legacy synthesis recovery reviewer is invalid.")
    reviewed_at = receipt.get("reviewed_at_utc")
    if not isinstance(reviewed_at, str):
        raise ValueError("Legacy synthesis recovery timestamp is invalid.")
    try:
        parsed = datetime.fromisoformat(reviewed_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Legacy synthesis recovery timestamp is invalid.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise ValueError("Legacy synthesis recovery timestamp must be UTC.")

    candidate_by_id = {item["candidate_id"]: item for item in candidates}
    decisions = receipt.get("item_decisions")
    if not isinstance(decisions, list) or len(decisions) != len(
        template["item_decisions"]
    ):
        raise ValueError("Every legacy synthesis item requires a decision.")
    repaired = deepcopy(result)
    excluded_items = []
    escalated_items = 0
    for index, (expected, decision) in enumerate(
        zip(template["item_decisions"], decisions)
    ):
        expected_fields = set(expected)
        if not isinstance(decision, dict) or set(decision) != expected_fields:
            raise ValueError("Legacy synthesis item decision is malformed.")
        if any(
            decision.get(field) != expected[field]
            for field in (
                "field",
                "index",
                "item_sha256",
                "issue_codes",
                "proposed_evidence_ids",
                "eligible_candidate_ids",
                "suggested_candidate_ids",
            )
        ):
            raise ValueError("Legacy synthesis item decision order changed.")
        rationale_code = decision.get("rationale_code")
        rationale = decision.get("rationale")
        if (
            not isinstance(rationale, str)
            or not rationale.strip()
            or len(rationale) > _MAX_REVIEW_RATIONALE_CHARS
        ):
            raise ValueError("Legacy synthesis decision requires a bounded rationale.")
        field, item_index = expected["field"], expected["index"]
        item = repaired[field][item_index]
        action = decision.get("decision")
        if action == "escalate":
            if (
                not isinstance(rationale_code, str)
                or rationale_code not in _ESCALATE_REASONS
                or decision.get("candidate_ids") != []
                or decision.get("evidence_ids") != []
            ):
                raise ValueError("Escalated synthesis items require a valid reason code.")
            escalated_items += 1
            continue
        if action == "exclude":
            if (
                not isinstance(rationale_code, str)
                or rationale_code not in _EXCLUDE_REASONS
                or decision.get("candidate_ids") != []
                or decision.get("evidence_ids") != []
            ):
                raise ValueError("Excluded synthesis items cannot have mappings.")
            excluded_items.append(
                {
                    "field": field,
                    "index": item_index,
                    "item_sha256": _digest(item),
                    "rationale_code": rationale_code,
                }
            )
            item["_reviewed_exclude"] = True
            continue
        if (
            action != "map"
            or not isinstance(rationale_code, str)
            or rationale_code not in _MAP_REASONS
        ):
            raise ValueError(
                "Every legacy synthesis decision must be map, exclude, or escalate."
            )
        candidate_ids = decision.get("candidate_ids")
        evidence_ids = decision.get("evidence_ids")
        eligible = set(expected["eligible_candidate_ids"])
        if (
            not isinstance(candidate_ids, list)
            or not candidate_ids
            or any(not isinstance(candidate_id, str) for candidate_id in candidate_ids)
            or len(set(candidate_ids)) != len(candidate_ids)
            or any(candidate_id not in eligible for candidate_id in candidate_ids)
            or not isinstance(evidence_ids, list)
            or not evidence_ids
            or any(not isinstance(value, str) for value in evidence_ids)
            or len(set(evidence_ids)) != len(evidence_ids)
        ):
            raise ValueError("Legacy synthesis mapping is outside eligible candidates.")
        selected = [candidate_by_id[candidate_id] for candidate_id in candidate_ids]
        selected_evidence = [set(candidate["evidence_ids"]) for candidate in selected]
        canonical_evidence = {
            row["source_id"]
            for row in _validate_evidence_ids(
                evidence_ids, paragraph_by_id, "recovery evidence"
            )
        }
        if (
            not canonical_evidence.issubset(set().union(*selected_evidence))
            or any(
                not canonical_evidence.intersection(candidate_evidence)
                for candidate_evidence in selected_evidence
            )
        ):
            raise ValueError("Legacy synthesis evidence exceeds its selected candidates.")
        item["candidate_ids"] = list(candidate_ids)
        item["evidence_ids"] = sorted(canonical_evidence)
        item.pop("_reviewed_exclude", None)

    excluded_indexes = {
        (row["field"], row["index"]) for row in excluded_items
    }
    if escalated_items:
        raise ValueError(
            "Legacy synthesis review has escalated items; no recovered draft was published."
        )
    for field, _ in (("glossary", "glossary"), *_CATEGORIES.items()):
        repaired[field] = [
            item
            for index, item in enumerate(repaired[field])
            if (field, index) not in excluded_indexes
        ]

    missing_decisions = receipt.get("missing_glossary_decisions")
    if not isinstance(missing_decisions, list) or len(
        missing_decisions
    ) != len(template["missing_glossary_decisions"]):
        raise ValueError("Every omitted glossary source requires a decision.")
    restored_terms = []
    excluded_terms = []
    escalated_terms = 0
    for expected, decision in zip(
        template["missing_glossary_decisions"], missing_decisions
    ):
        if (
            not isinstance(decision, dict)
            or set(decision) != set(expected)
            or decision.get("source_term_sha256")
            != expected["source_term_sha256"]
            or decision.get("eligible_candidate_ids")
            != expected["eligible_candidate_ids"]
        ):
            raise ValueError("Missing glossary decision is malformed.")
        rationale_code = decision.get("rationale_code")
        rationale = decision.get("rationale")
        if (
            not isinstance(rationale, str)
            or not rationale.strip()
            or len(rationale) > _MAX_REVIEW_RATIONALE_CHARS
        ):
            raise ValueError(
                "Missing glossary decision requires a bounded rationale."
            )
        action = decision.get("decision")
        if action == "escalate":
            if (
                not isinstance(rationale_code, str)
                or rationale_code not in _ESCALATE_REASONS
                or decision.get("candidate_id") != ""
                or decision.get("evidence_ids") != []
            ):
                raise ValueError(
                    "Escalated glossary decisions require a valid reason code."
                )
            escalated_terms += 1
            continue
        if action == "exclude":
            if (
                not isinstance(rationale_code, str)
                or rationale_code not in _EXCLUDE_REASONS
                or decision.get("candidate_id") != ""
                or decision.get("evidence_ids") != []
            ):
                raise ValueError("Excluded glossary source cannot have a mapping.")
            excluded_terms.append(
                {
                    "source_term_sha256": expected["source_term_sha256"],
                    "rationale_code": rationale_code,
                }
            )
            continue
        candidate_id = decision.get("candidate_id")
        if (
            action != "restore_candidate"
            or not isinstance(rationale_code, str)
            or rationale_code not in _MAP_REASONS
            or not isinstance(candidate_id, str)
            or candidate_id not in expected["eligible_candidate_ids"]
        ):
            raise ValueError("Missing glossary source requires restore or exclude.")
        candidate = candidate_by_id[candidate_id]
        evidence_ids = decision.get("evidence_ids")
        if (
            not isinstance(evidence_ids, list)
            or not evidence_ids
            or any(not isinstance(value, str) for value in evidence_ids)
            or len(set(evidence_ids)) != len(evidence_ids)
            or any(value not in candidate["evidence_ids"] for value in evidence_ids)
        ):
            raise ValueError("Restored glossary evidence is outside its candidate.")
        restored_terms.append(
            {
                "src": candidate["src"],
                "dst": candidate["dst"],
                "info": candidate.get("info", ""),
                "candidate_ids": [candidate_id],
                "evidence_ids": list(evidence_ids),
            }
        )
    if escalated_terms:
        raise ValueError(
            "Legacy glossary review has escalated terms; no recovered draft was published."
        )
    repaired["glossary"].extend(restored_terms)
    for item in repaired["glossary"]:
        item.pop("_reviewed_exclude", None)

    units = validate_synthesis_scope(
        repaired,
        candidates,
        paragraph_by_id,
        synthesis_batch_id,
        allow_reviewed_glossary_exclusions=True,
    )
    return {
        "status": "reviewed",
        "result": repaired,
        "units": units,
        "excluded_items": excluded_items,
        "excluded_glossary_sources": excluded_terms,
        "restored_glossary_sources": [
            _digest(item["src"]) for item in restored_terms
        ],
        "result_sha256": _digest(repaired),
        "decisions_sha256": _digest(
            {
                "item_decisions": decisions,
                "missing_glossary_decisions": missing_decisions,
            }
        ),
    }


def prepare_evidence_review(result, candidates, paragraph_by_id):
    """Build an in-memory review packet; it contains sensitive book content."""
    report = diagnose_synthesis_evidence(result, candidates, paragraph_by_id)
    candidate_ids = [candidate.get("candidate_id") for candidate in candidates]
    if (
        any(not isinstance(value, str) or not value for value in candidate_ids)
        or len(set(candidate_ids)) != len(candidate_ids)
    ):
        raise ValueError("Candidate identifiers must be unique.")
    cases = []
    for finding in report["findings"]:
        field, index = finding["field"], finding["index"]
        item = result[field][index]
        if not isinstance(item, dict):
            continue
        eligible = []
        for candidate in candidates:
            if field == "glossary":
                matches = (
                    candidate.get("kind") == "glossary"
                    and candidate.get("src") == item.get("src")
                    and candidate.get("dst") == item.get("dst")
                )
            else:
                matches = (
                    candidate.get("kind") == "claim"
                    and candidate.get("category") == _CATEGORIES[field]
                )
            if not matches:
                continue
            evidence_ids = candidate["evidence_ids"]
            if not evidence_ids or any(value not in paragraph_by_id for value in evidence_ids):
                raise ValueError("Candidate evidence does not match source.")
            eligible.append({
                "candidate": deepcopy(candidate),
                "evidence": [
                    {"source_id": source_id, "text": paragraph_by_id[source_id].text}
                    for source_id in evidence_ids
                ],
            })
        cases.append({
            "field": field, "index": index, "issue": finding["issue"],
            "item": deepcopy(item), "eligible": eligible,
        })
    return {"binding": report, "cases": cases}


def apply_evidence_review(result, candidates, paragraph_by_id, decisions, synthesis_batch_id):
    """Apply reviewed mappings in memory and re-run strict synthesis validation.

    A decision is a review assertion, not identity authentication or proof of
    semantic correctness. No checkpoint, receipt, or publication is written.
    """
    from scripts.auto_extract_knowledge import _validate_full_book_synthesis_result

    packet = prepare_evidence_review(result, candidates, paragraph_by_id)
    if not isinstance(decisions, dict) or set(decisions) != {"binding", "items"}:
        raise ValueError("Evidence review decisions are invalid.")
    if decisions["binding"] != packet["binding"]:
        raise ValueError("Evidence review inputs changed.")
    items = decisions["items"]
    if not isinstance(items, list) or len(items) != len(packet["cases"]):
        raise ValueError("Every evidence review case requires a decision.")
    if packet["binding"]["missing_glossary_term_count"] or packet["binding"]["extra_glossary_term_count"]:
        raise ValueError("Glossary source coverage requires separate resolution.")
    if len(packet["cases"]) != len(packet["binding"]["findings"]):
        raise ValueError("Malformed review cases cannot be repaired.")
    indexed = {}
    for decision in items:
        if not isinstance(decision, dict) or set(decision) != {
            "field", "index", "decision", "candidate_id", "evidence_ids", "rationale"
        }:
            raise ValueError("Evidence review decision fields are invalid.")
        key = (decision["field"], decision["index"])
        if key in indexed:
            raise ValueError("Duplicate evidence review decision.")
        indexed[key] = decision
    repaired = deepcopy(result)
    for case in packet["cases"]:
        decision = indexed.get((case["field"], case["index"]))
        if decision is None or decision["decision"] != "replace":
            raise ValueError("Rejected or escalated evidence cannot be applied.")
        rationale = decision["rationale"]
        if not isinstance(rationale, str) or not rationale.strip() or len(rationale) > 1000:
            raise ValueError("Evidence review rationale is invalid.")
        matches = [
            row for row in case["eligible"]
            if row["candidate"]["candidate_id"] == decision["candidate_id"]
        ]
        ids = decision["evidence_ids"]
        if (
            len(matches) != 1 or not isinstance(ids, list) or not ids
            or any(not isinstance(value, str) for value in ids)
            or len(set(ids)) != len(ids)
            or any(value not in matches[0]["candidate"]["evidence_ids"] for value in ids)
        ):
            raise ValueError("Reviewed mapping is outside the selected candidate.")
        repaired[case["field"]][case["index"]]["evidence_ids"] = list(ids)
    units = _validate_full_book_synthesis_result(
        repaired, candidates, paragraph_by_id, synthesis_batch_id
    )
    return {
        "binding": packet["binding"],
        "decisions": deepcopy(items),
        "derived_result_sha256": _digest(repaired),
        "result": repaired,
        "units": units,
    }
