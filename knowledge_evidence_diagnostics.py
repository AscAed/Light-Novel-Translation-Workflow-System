"""Non-mutating diagnostics for full-book synthesis evidence.

This module does not approve repairs, access credentials, or call a provider.
"""

import hashlib
import json
from copy import deepcopy


_CATEGORIES = {
    "summary_claims": "summary",
    "worldbuilding_claims": "worldbuilding",
    "narrative_voice_claims": "narrative_voice",
}


def _digest(value):
    serialized = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def diagnose_synthesis_evidence(result, candidates, paragraph_by_id):
    """Return content-free diagnostics bound to the supplied in-memory inputs.

    Inputs must already have been verified against their source bundle and
    checkpoint lineage by the caller. This report alone is not an approval.
    """
    from scripts.auto_extract_knowledge import _validate_evidence_ids

    if not isinstance(result, dict) or not isinstance(candidates, list):
        raise ValueError("Invalid synthesis diagnostic input.")
    if not isinstance(paragraph_by_id, dict):
        raise ValueError("Invalid source paragraph index.")
    expected = {"glossary", *_CATEGORIES}
    if set(result) != expected or any(
        not isinstance(result[field], list) for field in expected
    ):
        raise ValueError("Invalid synthesis diagnostic response shape.")
    if any(
        not isinstance(candidate, dict)
        or not isinstance(candidate.get("evidence_ids"), list)
        for candidate in candidates
    ):
        raise ValueError("Invalid synthesis diagnostic candidate input.")

    allowed = {
        source_id for candidate in candidates
        for source_id in candidate["evidence_ids"]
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

    input_terms = {
        candidate.get("src") for candidate in candidates
        if candidate.get("kind") == "glossary" and isinstance(candidate.get("src"), str)
    }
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
