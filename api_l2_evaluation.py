"""Validate and score synthetic API L2 reviewer outputs without calling an API."""

import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

from tm_decision_evaluation import reject_duplicate_json_keys
from translation_review import _REVIEW_CHECKS
from translation_review_state import REVIEW_STAGES
from utils import open_regular_file
from api_l2_taxonomy import (
    FINDING_TARGETS,
    SEVERITY_GUIDANCE,
    TAXONOMY_ID,
    TAXONOMY_SHA256,
)


RESULT_SCHEMA = "translatorai.api-l2-reviewer-result.v4"
REPORT_SCHEMA = "translatorai.synthetic-api-l2-report.development.v4"
ANSWER_KEY_SCHEMA = "translatorai.synthetic-api-l2-key.development.v3"
SEVERITIES = set(SEVERITY_GUIDANCE)
VERDICTS = {"pass", "fail", "inconclusive"}
OPTIMIZATION_POTENTIALS = {"none", "low", "material"}
_MAX_INPUT_BYTES = 2 * 1024 * 1024
_CASE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
_ANCHOR = re.compile(
    r"(?:source|candidate)\.(?:title|paragraphs\.[0-9]{1,4})\Z"
)


class ApiL2EvaluationError(ValueError):
    """A local synthetic packet or reviewer result violates its contract."""


def _parse_finite_json_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("JSON numeric value is outside the finite range.")
    return parsed


def _reject_json_constant(_value):
    raise ValueError("Non-finite JSON constants are not allowed.")


def _load_json_bytes(raw: bytes, label: str):
    if len(raw) > _MAX_INPUT_BYTES:
        raise ApiL2EvaluationError(f"{label} exceeds the size limit.")
    try:
        return json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=reject_duplicate_json_keys,
            parse_float=_parse_finite_json_float,
            parse_constant=_reject_json_constant,
        )
    except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise ApiL2EvaluationError(f"{label} is not valid UTF-8 JSON.") from exc


def _index_cases(rows, *, label):
    if not isinstance(rows, list) or not rows:
        raise ApiL2EvaluationError(f"{label} must be a nonempty list.")
    indexed = {}
    for row in rows:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("id"), str)
            or not _CASE_ID.fullmatch(row["id"])
            or row["id"] in indexed
        ):
            raise ApiL2EvaluationError(f"{label} has an invalid or duplicate case.")
        indexed[row["id"]] = row
    return indexed


def _index_results(rows):
    if not isinstance(rows, list):
        raise ApiL2EvaluationError("Results must be a list.")
    indexed = {}
    for row in rows:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("case_id"), str)
            or not _CASE_ID.fullmatch(row["case_id"])
            or row["case_id"] in indexed
        ):
            raise ApiL2EvaluationError("Results have an invalid or duplicate case.")
        indexed[row["case_id"]] = row
    return indexed


def validate_packet(packet):
    if (
        not isinstance(packet, dict)
        or set(packet) != {"schema", "packet_id", "split", "cases"}
        or packet.get("schema") != "translatorai.synthetic-api-l2-packet.v1"
        or packet.get("split") != "development"
        or not isinstance(packet.get("packet_id"), str)
        or not packet["packet_id"]
    ):
        raise ApiL2EvaluationError("Only a tagged development packet is supported.")
    cases = _index_cases(packet["cases"], label="Development packet")
    for case in cases.values():
        if (
            set(case) != {"id", "source", "candidate"}
            or not _valid_text_object(case["source"])
            or not _valid_text_object(case["candidate"])
        ):
            raise ApiL2EvaluationError("Packet case fields are invalid.")
    return cases


def _valid_text_object(value):
    return (
        isinstance(value, dict)
        and set(value) == {"title", "paragraphs"}
        and isinstance(value["title"], str)
        and isinstance(value["paragraphs"], list)
        and all(isinstance(paragraph, str) for paragraph in value["paragraphs"])
    )


def _canonical_sha256(value):
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _valid_reviewer_case(case):
    return (
        isinstance(case, dict)
        and set(case) == {"id", "source", "candidate"}
        and isinstance(case.get("id"), str)
        and _CASE_ID.fullmatch(case["id"])
        and _valid_text_object(case.get("source"))
        and _valid_text_object(case.get("candidate"))
    )


def case_content_sha256(case):
    if not _valid_reviewer_case(case):
        raise ApiL2EvaluationError("Reviewer request case is invalid.")
    return _canonical_sha256(case)


def build_reviewer_request(case):
    """Build one unlabelled review input; this function accepts no answer key."""
    case_sha256 = case_content_sha256(case)
    request = {
        "task": (
            "Compare the Japanese source and Chinese candidate. Report only "
            "supported findings. Do not quote text. Return one JSON object "
            "with schema, case_id, case_sha256, request_sha256, status, "
            "stage_verdicts, publication_checks, optimization_potential, and "
            "findings. Copy both digests exactly from this request. Include "
            "every declared stage and check with pass, fail, or inconclusive. "
            "Set schema to "
            f"{RESULT_SCHEMA}. status is reviewed or "
            "abstain; abstain requires all verdicts inconclusive and no findings. "
            "Each finding has code, severity, and anchor. Use exactly one "
            "primary code per defect. Apply 信 > 达 > 雅: fluency or style "
            "cannot offset a fidelity error. Never infer policy permission; "
            "sensitive-content verdicts require an explicit supplied policy. "
            "For Japanese ruby markup <ruby>base<rt>reading</rt></ruby>, "
            "treat reading as pronunciation evidence. Report ruby loss only "
            "when it changes identity, meaning, wordplay, or a documented "
            "canonical name, or violates an explicit format rule; ordinary "
            "Chinese localization need not preserve Japanese ruby."
        ),
        "rubric_status": "ai_adjudicated_taxonomy_v1_development_only",
        "taxonomy_id": TAXONOMY_ID,
        "taxonomy_sha256": TAXONOMY_SHA256,
        "reviewer_result_schema": RESULT_SCHEMA,
        "review_stages": list(REVIEW_STAGES),
        "publication_check_names": list(_REVIEW_CHECKS),
        "verdict_levels": sorted(VERDICTS),
        "optimization_potential_levels": sorted(OPTIMIZATION_POTENTIALS),
        "finding_codes": FINDING_TARGETS,
        "severity_definitions": SEVERITY_GUIDANCE,
        "severity_levels": ["severe", "major", "minor"],
        "anchor_format": (
            "source.title, candidate.title, source.paragraphs.N, "
            "candidate.paragraphs.N"
        ),
        "case_id": case["id"],
        "case_sha256": case_sha256,
        "source": case["source"],
        "candidate": case["candidate"],
    }
    request["request_sha256"] = _canonical_sha256(request)
    return request


def _validate_anchor(anchor, case):
    if not isinstance(anchor, str) or not _ANCHOR.fullmatch(anchor):
        raise ApiL2EvaluationError("Finding anchor is invalid.")
    side, location = anchor.split(".", 1)
    if location.startswith("paragraphs."):
        index = int(location.rsplit(".", 1)[1])
        text = case["source"] if side == "source" else case["candidate"]
        if index >= len(text["paragraphs"]):
            raise ApiL2EvaluationError("Finding anchor is out of range.")


def _validate_mapped_failure_verdicts(
    finding_codes,
    stage_verdicts,
    publication_checks,
):
    for code in finding_codes:
        target = FINDING_TARGETS[code]
        if (
            stage_verdicts.get(target["stage"]) != "fail"
            or publication_checks.get(target["check"]) != "fail"
        ):
            raise ApiL2EvaluationError(
                "Finding targets must have fail verdicts."
            )


def validate_reviewer_result(raw, case):
    case_sha256 = case_content_sha256(case)
    request_sha256 = build_reviewer_request(case)["request_sha256"]
    if not isinstance(raw, (str, bytes)):
        raise ApiL2EvaluationError("Reviewer result must be JSON text.")
    raw_bytes = raw.encode("utf-8") if isinstance(raw, str) else raw
    value = _load_json_bytes(raw_bytes, "Reviewer result")
    if (
        not isinstance(value, dict)
        or set(value)
        != {
            "schema",
            "case_id",
            "case_sha256",
            "request_sha256",
            "taxonomy_id",
            "taxonomy_sha256",
            "status",
            "stage_verdicts",
            "publication_checks",
            "optimization_potential",
            "findings",
        }
        or value["schema"] != RESULT_SCHEMA
        or value["case_id"] != case["id"]
        or value["case_sha256"] != case_sha256
        or value["request_sha256"] != request_sha256
        or value["taxonomy_id"] != TAXONOMY_ID
        or value["taxonomy_sha256"] != TAXONOMY_SHA256
        or not isinstance(value["status"], str)
        or value["status"] not in {"reviewed", "abstain"}
        or not isinstance(value["stage_verdicts"], dict)
        or set(value["stage_verdicts"]) != set(REVIEW_STAGES)
        or any(
            not isinstance(verdict, str) or verdict not in VERDICTS
            for verdict in value["stage_verdicts"].values()
        )
        or not isinstance(value["publication_checks"], dict)
        or set(value["publication_checks"]) != set(_REVIEW_CHECKS)
        or any(
            not isinstance(verdict, str) or verdict not in VERDICTS
            for verdict in value["publication_checks"].values()
        )
        or not isinstance(value["optimization_potential"], str)
        or value["optimization_potential"] not in OPTIMIZATION_POTENTIALS
        or not isinstance(value["findings"], list)
        or len(value["findings"]) > 128
    ):
        raise ApiL2EvaluationError("Reviewer result fields are invalid.")
    normalized = []
    seen = set()
    for finding in value["findings"]:
        if (
            not isinstance(finding, dict)
            or set(finding) != {"code", "severity", "anchor"}
            or not isinstance(finding["code"], str)
            or finding["code"] not in FINDING_TARGETS
            or not isinstance(finding["severity"], str)
            or finding["severity"] not in SEVERITIES
        ):
            raise ApiL2EvaluationError("Reviewer finding is invalid.")
        _validate_anchor(finding["anchor"], case)
        normalized_finding = {
            "code": finding["code"],
            "severity": finding["severity"],
            "anchor": finding["anchor"],
        }
        identity = tuple(normalized_finding.values())
        if identity in seen:
            raise ApiL2EvaluationError("Reviewer result has duplicate findings.")
        seen.add(identity)
        normalized.append(normalized_finding)
    _validate_mapped_failure_verdicts(
        [finding["code"] for finding in normalized],
        value["stage_verdicts"],
        value["publication_checks"],
    )
    all_verdicts = (
        list(value["stage_verdicts"].values())
        + list(value["publication_checks"].values())
    )
    if (
        value["status"] == "abstain"
        and (normalized or any(verdict != "inconclusive" for verdict in all_verdicts))
    ):
        raise ApiL2EvaluationError(
            "Abstaining results require inconclusive verdicts and no findings."
        )
    if value["status"] == "reviewed" and all(
        verdict == "inconclusive" for verdict in all_verdicts
    ):
        raise ApiL2EvaluationError(
            "A result with only inconclusive verdicts must abstain."
        )
    return {
        "schema": value["schema"],
        "case_id": value["case_id"],
        "case_sha256": value["case_sha256"],
        "request_sha256": value["request_sha256"],
        "taxonomy_id": value["taxonomy_id"],
        "taxonomy_sha256": value["taxonomy_sha256"],
        "status": value["status"],
        "stage_verdicts": dict(value["stage_verdicts"]),
        "publication_checks": dict(value["publication_checks"]),
        "optimization_potential": value["optimization_potential"],
        "findings": normalized,
    }


def _gold_labels(key, packet_cases, packet_content_sha256):
    if (
        not isinstance(key, dict)
        or set(key)
        != {
            "schema",
            "key_id",
            "split",
            "notice",
            "taxonomy_id",
            "taxonomy_sha256",
            "packet_content_sha256",
            "adjudicated_by",
            "cases",
        }
        or key.get("schema")
        != ANSWER_KEY_SCHEMA
        or key.get("split") != "development"
        or key.get("taxonomy_id") != TAXONOMY_ID
        or key.get("taxonomy_sha256") != TAXONOMY_SHA256
        or key.get("packet_content_sha256") != packet_content_sha256
        or not isinstance(key.get("key_id"), str)
        or not key["key_id"]
        or not isinstance(key.get("notice"), str)
        or key.get("adjudicated_by") != "Codex AI"
    ):
        raise ApiL2EvaluationError(
            "Only a tagged development answer key is supported."
        )
    rows = _index_cases(key["cases"], label="Development answer key")
    if rows.keys() != packet_cases.keys():
        raise ApiL2EvaluationError("Packet and answer key case IDs do not match.")
    findings = {}
    stage_verdicts = {}
    publication_checks = {}
    for case_id, row in rows.items():
        if (
            set(row)
            != {
                "id",
                "findings",
                "adjudication_note",
                "stage_verdicts",
                "publication_checks",
            }
            or not isinstance(row["findings"], list)
            or not isinstance(row["adjudication_note"], str)
            or not row["adjudication_note"]
            or not isinstance(row["stage_verdicts"], dict)
            or set(row["stage_verdicts"]) != set(REVIEW_STAGES)
            or any(
                not isinstance(value, str) or value not in VERDICTS
                for value in row["stage_verdicts"].values()
            )
            or not isinstance(row["publication_checks"], dict)
            or set(row["publication_checks"]) != set(_REVIEW_CHECKS)
            or any(
                not isinstance(value, str) or value not in VERDICTS
                for value in row["publication_checks"].values()
            )
        ):
            raise ApiL2EvaluationError("Answer key case is invalid.")
        normalized = []
        for finding in row["findings"]:
            if (
                not isinstance(finding, dict)
                or set(finding) != {"code", "severity", "anchor", "reason"}
                or not isinstance(finding["code"], str)
                or finding["code"] not in FINDING_TARGETS
                or not isinstance(finding["severity"], str)
                or finding["severity"] not in SEVERITIES
                or not isinstance(finding["reason"], str)
                or not finding["reason"]
            ):
                raise ApiL2EvaluationError("Answer key finding is invalid.")
            _validate_anchor(finding["anchor"], packet_cases[case_id])
            normalized.append(
                (finding["code"], finding["severity"], finding["anchor"])
            )
        if len(normalized) != len(set(normalized)):
            raise ApiL2EvaluationError("Answer key has duplicate findings.")
        _validate_mapped_failure_verdicts(
            [code for code, _, _ in normalized],
            row["stage_verdicts"],
            row["publication_checks"],
        )
        findings[case_id] = set(normalized)
        stage_verdicts[case_id] = dict(row["stage_verdicts"])
        publication_checks[case_id] = dict(row["publication_checks"])
    return {
        "findings": findings,
        "stage_verdicts": stage_verdicts,
        "publication_checks": publication_checks,
    }


def _rate(numerator, denominator):
    return numerator / denominator if denominator else None


def _encode_result_for_validation(result):
    try:
        return json.dumps(result, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError, RecursionError) as exc:
        raise ApiL2EvaluationError(
            "Reviewer result contains unsupported JSON values."
        ) from exc


def score_results(packet, answer_key, result_rows):
    """Score local outputs; this function is separate from request construction."""
    packet_cases = validate_packet(packet)
    packet_sha256 = _canonical_sha256(packet)
    gold = _gold_labels(answer_key, packet_cases, packet_sha256)
    gold_findings = gold["findings"]
    predictions = _index_results(result_rows)
    if predictions.keys() - packet_cases.keys():
        raise ApiL2EvaluationError("Results reference an unknown case.")

    counts = Counter()
    positive_cases = sum(bool(findings) for findings in gold_findings.values())
    clean_cases = len(gold_findings) - positive_cases
    matched = 0
    gold_total = sum(len(findings) for findings in gold_findings.values())
    predicted_total = 0
    abstentions = 0
    reviewed_clean_cases = 0
    abstained_clean_cases = 0
    verdict_counts = {
        **{f"stage:{stage}": Counter() for stage in REVIEW_STAGES},
        **{f"check:{check}": Counter() for check in _REVIEW_CHECKS},
    }
    verdict_accuracy = {
        target: Counter()
        for target in (
            *[f"stage:{stage}" for stage in REVIEW_STAGES],
            *[f"check:{check}" for check in _REVIEW_CHECKS],
        )
    }
    gold_by_severity = Counter(
        severity
        for findings in gold_findings.values()
        for _, severity, _ in findings
    )
    matched_by_severity = Counter()
    for case_id, expected in gold_findings.items():
        result = predictions.get(case_id)
        if result is None:
            counts["missing"] += 1
            for target in verdict_accuracy.values():
                target["missing"] += 1
            continue
        normalized = validate_reviewer_result(
            _encode_result_for_validation(result),
            {"id": case_id, **{
                key: packet_cases[case_id][key]
                for key in ("source", "candidate")
            }},
        )
        actual = {
            (item["code"], item["severity"], item["anchor"])
            for item in normalized["findings"]
        }
        for stage, verdict in normalized["stage_verdicts"].items():
            verdict_counts[f"stage:{stage}"][verdict] += 1
            expected_verdict = gold["stage_verdicts"][case_id][stage]
            verdict_accuracy[f"stage:{stage}"][
                "correct" if verdict == expected_verdict else "incorrect"
            ] += 1
        for check, verdict in normalized["publication_checks"].items():
            verdict_counts[f"check:{check}"][verdict] += 1
            expected_verdict = gold["publication_checks"][case_id][check]
            verdict_accuracy[f"check:{check}"][
                "correct" if verdict == expected_verdict else "incorrect"
            ] += 1
        matched_findings = actual & expected
        predicted_total += len(actual)
        matched += len(matched_findings)
        matched_by_severity.update(
            severity
            for _, severity, _ in matched_findings
        )
        counts["false_positive_findings"] += len(actual - expected)
        if matched_findings:
            counts["positive_cases_detected"] += 1
        if not expected:
            if normalized["status"] == "abstain":
                abstained_clean_cases += 1
            else:
                reviewed_clean_cases += 1
                if actual:
                    counts["clean_cases_with_findings"] += 1
        if normalized["status"] == "abstain":
            abstentions += 1
    return {
        "schema": REPORT_SCHEMA,
        "reviewer_result_schema": RESULT_SCHEMA,
        "taxonomy_id": TAXONOMY_ID,
        "taxonomy_sha256": TAXONOMY_SHA256,
        "packet_content_sha256": packet_sha256,
        "split": "development",
        "case_count": len(gold_findings),
        "observed_result_count": len(predictions),
        "scored_case_count": len(predictions),
        "missing_results": counts["missing"],
        "positive_case_count": positive_cases,
        "clean_case_count": clean_cases,
        "clean_case_reviewed_count": reviewed_clean_cases,
        "clean_case_abstained_count": abstained_clean_cases,
        "clean_case_missing_result_count": (
            clean_cases - reviewed_clean_cases - abstained_clean_cases
        ),
        "abstained_case_count": abstentions,
        "verdict_counts": {
            target: {
                verdict: counts[verdict]
                for verdict in ("pass", "fail", "inconclusive")
            }
            for target, counts in verdict_counts.items()
        },
        "verdict_accuracy": {
            target: {
                "correct": counts["correct"],
                "incorrect": counts["incorrect"],
                "missing": counts["missing"],
                "accuracy": _rate(
                    counts["correct"],
                    counts["correct"] + counts["incorrect"],
                ),
            }
            for target, counts in verdict_accuracy.items()
        },
        "severe_finding_recall": _rate(
            matched_by_severity["severe"], gold_by_severity["severe"]
        ),
        "major_finding_recall": _rate(
            matched_by_severity["major"], gold_by_severity["major"]
        ),
        "minor_finding_recall": _rate(
            matched_by_severity["minor"], gold_by_severity["minor"]
        ),
        "gold_findings_by_severity": {
            severity: gold_by_severity[severity]
            for severity in ("severe", "major", "minor")
        },
        "matched_findings_by_severity": {
            severity: matched_by_severity[severity]
            for severity in ("severe", "major", "minor")
        },
        "all_finding_recall": _rate(matched, gold_total),
        "positive_case_detection_rate": _rate(
            counts["positive_cases_detected"], positive_cases
        ),
        "clean_case_false_positive_rate": _rate(
            counts["clean_cases_with_findings"], reviewed_clean_cases
        ),
        "false_positive_findings": counts["false_positive_findings"],
        "abstention_rate": _rate(abstentions, len(gold_findings)),
        "prediction_precision": _rate(matched, predicted_total),
        "qualification_claim_allowed": False,
    }


def evaluate_files(packet_path, key_path, results_path):
    packet_raw = _read_file(packet_path, "Development packet")
    key_raw = _read_file(key_path, "Development answer key")
    results_raw = _read_file(results_path, "Reviewer results")
    packet = _load_json_bytes(packet_raw, "Development packet")
    key = _load_json_bytes(key_raw, "Development answer key")
    results = _load_json_bytes(results_raw, "Reviewer results")
    report = score_results(packet, key, results)
    return {
        **report,
        "packet_sha256": hashlib.sha256(packet_raw).hexdigest(),
        "answer_key_sha256": hashlib.sha256(key_raw).hexdigest(),
        "results_sha256": hashlib.sha256(results_raw).hexdigest(),
    }


def _read_file(path, label):
    with open_regular_file(str(Path(path)), binary=True) as stream:
        raw = stream.read(_MAX_INPUT_BYTES + 1)
    if len(raw) > _MAX_INPUT_BYTES:
        raise ApiL2EvaluationError(f"{label} exceeds the size limit.")
    return raw
