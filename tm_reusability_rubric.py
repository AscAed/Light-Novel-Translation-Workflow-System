"""Shared translation-memory reusability score rubric."""

TM_REUSABILITY_SCORE_POLICY_ID = "tm-reusability-score-0-4-v1"
TM_REUSABILITY_SCORE_LABEL_SCHEMA = (
    "translatorai.tm-decision-human-score-labels.v1"
)
TM_REUSABILITY_SCORE_CRITERIA = (
    "The candidate is not meaningfully relevant to the query and is not reusable.",
    "The candidate is relevant, but its translation has a material fidelity problem.",
    "The candidate is relevant and mostly faithful, but needs substantial correction or context.",
    "The candidate is relevant and faithful, with at most a minor reuse caveat.",
    "The candidate is directly relevant and its translation is strongly faithful and reusable.",
)
