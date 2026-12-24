"""Versioned API L2 finding taxonomy, adjudicated for development use."""

from __future__ import annotations

import hashlib
import json


TAXONOMY_ID = "translatorai.api-l2-finding-taxonomy.v1"

SEVERITY_GUIDANCE = {
    "severe": (
        "Reverses or omits a key fact, prohibition, instruction, causal "
        "relation, or critical reference so a material passage conveys a "
        "substantially wrong meaning."
    ),
    "major": (
        "Materially impairs understanding, characterization, an important "
        "term, continuity, or readability without reaching the severe level."
    ),
    "minor": (
        "A localized grammar, structure, ruby, or tone defect that does not "
        "change key meaning or materially impair understanding."
    ),
}

FINDING_TARGETS = {
    "fidelity.semantic_shift": {
        "definition": (
            "Changes source-supported meaning, polarity, fact, reference, or "
            "relationship. Use for a materially misleading title."
        ),
        "stage": "fidelity",
        "check": "fidelity",
    },
    "completeness.omission": {
        "definition": (
            "Leaves out meaning-bearing source content that is not preserved "
            "elsewhere in the candidate."
        ),
        "stage": "fidelity",
        "check": "completeness",
    },
    "completeness.unsupported_addition": {
        "definition": (
            "Adds a material factual claim unsupported by the source or "
            "approved, version-bound context."
        ),
        "stage": "fidelity",
        "check": "completeness",
    },
    "terminology.inconsistent_or_wrong": {
        "definition": (
            "Uses a required name, term, or approved glossary entry "
            "incorrectly or inconsistently."
        ),
        "stage": "fidelity",
        "check": "terminology",
    },
    "fluency.language_error": {
        "definition": (
            "Chinese grammar or phrasing materially impedes comprehension; "
            "ordinary stylistic variation is not an error."
        ),
        "stage": "fluency",
        "check": "readability",
    },
    "style.character_voice_mismatch": {
        "definition": (
            "Dialogue materially departs from source-supported characterization "
            "or an approved, version-bound voice guide."
        ),
        "stage": "style",
        "check": "character_voice",
    },
    "style.narrative_voice_mismatch": {
        "definition": (
            "Narration materially departs from source-supported register or "
            "an approved, version-bound narrative style guide."
        ),
        "stage": "style",
        "check": "readability",
    },
    "continuity.context_conflict": {
        "definition": (
            "Conflicts with a specific, approved, version-bound story fact; "
            "do not infer missing context."
        ),
        "stage": "fidelity",
        "check": "continuity",
    },
    "format.structure_mismatch": {
        "definition": (
            "Material paragraph ordering, boundaries, or required layout is "
            "lost; follow the project's explicit formatting rules."
        ),
        "stage": "fidelity",
        "check": "format",
    },
    "fidelity.ruby_reading_loss": {
        "definition": (
            "Loses ruby reading information only when it changes identity, "
            "meaning, wordplay, or a documented canonical name. Ordinary "
            "Chinese localization need not preserve Japanese ruby absent such "
            "evidence or an explicit format rule."
        ),
        "stage": "fidelity",
        "check": "fidelity",
    },
}

_CANONICAL_TAXONOMY = {
    "taxonomy_id": TAXONOMY_ID,
    "severity_guidance": SEVERITY_GUIDANCE,
    "finding_targets": FINDING_TARGETS,
    "finding_rule": (
        "One primary code per defect; use the most specific code. Severity is "
        "instance-specific. Stage/check verdicts are separate assessments and "
        "are not additional findings."
    ),
}
TAXONOMY_SHA256 = hashlib.sha256(
    json.dumps(
        _CANONICAL_TAXONOMY,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
).hexdigest()
