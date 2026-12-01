"""Analyze blinded reviewer forms against the synthetic development key."""

import csv
import hashlib
import io
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "gemini_quality_calibration"
PACKET_SCHEMA = "translatorai.synthetic-translation-review-packet.v1"
KEY_SCHEMA = "translatorai.synthetic-translation-review-key.development.v1"
REPORT_SCHEMA = "translatorai.gemini-quality-review-calibration-report.v1"
REVIEWER_COLUMNS = (
    "case_id",
    "reviewer_id",
    "finding_type",
    "category",
    "severity",
    "source_anchor",
    "candidate_anchor",
    "rationale",
    "confidence",
    "adequacy_1_to_5",
    "fluency_1_to_5",
    "voice_1_to_5",
)
_FINDING_TYPES = {"error", "no_error", "abstain", "preference", "question"}
_SEVERITIES = {"severe", "major", "minor"}
_MAX_FORM_BYTES = 2 * 1024 * 1024
_MAX_ROWS_PER_FORM = 1000
_MAX_CELL_LENGTH = 4096


class CalibrationInputError(ValueError):
    """A reviewer form or calibration fixture violates its local contract."""


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CalibrationInputError("Calibration JSON has duplicate keys.")
        result[key] = value
    return result


def _load_json_bytes(raw, label):
    try:
        return json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise CalibrationInputError(f"{label} is not valid UTF-8 JSON.") from exc


def load_development_calibration_materials():
    packet_bytes = (FIXTURE_DIR / "development.packet.json").read_bytes()
    key_bytes = (FIXTURE_DIR / "development.answer-key.json").read_bytes()
    packet = _load_json_bytes(packet_bytes, "Development packet")
    key = _load_json_bytes(key_bytes, "Development answer key")
    _validate_development_materials(packet, key)
    return packet, key, packet_bytes, key_bytes


def _validate_development_materials(packet, key):
    if (
        not isinstance(packet, dict)
        or packet.get("schema") != PACKET_SCHEMA
        or packet.get("split") != "development"
        or not isinstance(packet.get("packet_id"), str)
        or not isinstance(packet.get("cases"), list)
        or not packet["cases"]
    ):
        raise CalibrationInputError("Development packet contract is invalid.")
    if (
        not isinstance(key, dict)
        or set(key)
        != {
            "schema",
            "key_id",
            "split",
            "notice",
            "items",
            "controls",
        }
        or key.get("schema") != KEY_SCHEMA
        or key.get("split") != "development"
        or not isinstance(key.get("key_id"), str)
        or not isinstance(key.get("items"), list)
        or not isinstance(key.get("controls"), list)
        or not key["items"]
    ):
        raise CalibrationInputError("Development answer key contract is invalid.")

    cases = {}
    for case in packet["cases"]:
        if (
            not isinstance(case, dict)
            or not isinstance(case.get("case_id"), str)
            or case["case_id"] in cases
            or not isinstance(case.get("source_ja"), str)
            or not isinstance(case.get("candidate_zh"), str)
        ):
            raise CalibrationInputError("Development packet cases are invalid.")
        cases[case["case_id"]] = case
    if not set(cases).issuperset(
        item.get("case_id") for item in key["items"] + key["controls"]
        if isinstance(item, dict)
    ):
        raise CalibrationInputError(
            "Development key contains an unknown case reference."
        )
    if any(
        item.get("case_id", "").startswith("held")
        for item in key["items"] + key["controls"]
        if isinstance(item, dict)
    ):
        raise CalibrationInputError("Held-out labels are not allowed.")

    seen = set()
    for kind in ("items", "controls"):
        for item in key[kind]:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("case_id"), str)
                or item["case_id"] not in cases
                or not isinstance(item.get("source_anchor"), str)
                or not isinstance(item.get("candidate_anchor"), str)
                or not isinstance(item.get("expected_finding"), str)
            ):
                raise CalibrationInputError("Development key anchors are invalid.")
            identity = (
                kind,
                item["case_id"],
                _normalize(item["source_anchor"]),
                _normalize(item["candidate_anchor"]),
            )
            if identity in seen:
                raise CalibrationInputError("Development key has duplicate anchors.")
            seen.add(identity)
            case = cases[item["case_id"]]
            if (
                not _normalize(item["source_anchor"])
                or not _normalize(item["candidate_anchor"])
                or _normalize(item["source_anchor"])
                not in _normalize(case["source_ja"])
                or _normalize(item["candidate_anchor"])
                not in _normalize(case["candidate_zh"])
            ):
                raise CalibrationInputError(
                    "Development key anchor is not present in its case."
                )
            if kind == "items" and (
                item.get("severity") not in _SEVERITIES
                or not isinstance(item.get("category"), str)
                or not item["category"]
            ):
                raise CalibrationInputError(
                    "Development finding severity or category is invalid."
                )


def _normalize(value):
    return re.sub(
        r"\s+",
        " ",
        unicodedata.normalize("NFC", value).strip(),
    ).casefold()


def _anchor_contains(reported, expected):
    reported = _normalize(reported)
    expected = _normalize(expected)
    return bool(reported and expected and (reported in expected or expected in reported))


def _cell(value, field, row_number):
    if not isinstance(value, str):
        raise CalibrationInputError(f"Reviewer form row {row_number} is malformed.")
    value = value.strip()
    if len(value) > _MAX_CELL_LENGTH or any(
        ord(character) < 0x20 and character not in "\t\r\n"
        for character in value
    ):
        raise CalibrationInputError(
            f"Reviewer form row {row_number} has invalid {field}."
        )
    return value


def _parse_form(raw, case_map, form_number):
    if not isinstance(raw, bytes) or len(raw) > _MAX_FORM_BYTES:
        raise CalibrationInputError(
            f"Reviewer form {form_number} is invalid or too large."
        )
    try:
        text = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        if tuple(reader.fieldnames or ()) != REVIEWER_COLUMNS:
            raise CalibrationInputError(
                f"Reviewer form {form_number} has an unexpected header."
            )
        rows = []
        for row_number, source_row in enumerate(reader, start=2):
            if row_number > _MAX_ROWS_PER_FORM + 1:
                raise CalibrationInputError(
                    f"Reviewer form {form_number} has too many rows."
                )
            if None in source_row or any(value is None for value in source_row.values()):
                raise CalibrationInputError(
                    f"Reviewer form {form_number} has an invalid column count."
                )
            row = {
                field: _cell(source_row[field], field, row_number)
                for field in REVIEWER_COLUMNS
            }
            if not any(row.values()):
                continue
            case_id = row["case_id"]
            reviewer_id = row["reviewer_id"]
            finding_type = row["finding_type"].casefold()
            if case_id not in case_map:
                raise CalibrationInputError(
                    f"Reviewer form {form_number} contains a non-development case."
                )
            if (
                not reviewer_id
                or len(reviewer_id) > 128
                or any(ord(character) < 0x20 for character in reviewer_id)
            ):
                raise CalibrationInputError(
                    f"Reviewer form {form_number} has an invalid reviewer ID."
                )
            if finding_type not in _FINDING_TYPES:
                raise CalibrationInputError(
                    f"Reviewer form {form_number} has an invalid finding type."
                )
            row["finding_type"] = finding_type
            row["_row_number"] = row_number
            rows.append(row)
    except (UnicodeError, csv.Error) as exc:
        raise CalibrationInputError(
            f"Reviewer form {form_number} could not be parsed."
        ) from exc
    if not rows:
        raise CalibrationInputError(f"Reviewer form {form_number} is empty.")

    reviewer_ids = {row["reviewer_id"] for row in rows}
    if len(reviewer_ids) != 1:
        raise CalibrationInputError(
            f"Reviewer form {form_number} must contain one reviewer ID."
        )
    case_rows = {}
    for row in rows:
        case_rows.setdefault(row["case_id"], []).append(row)
        _validate_review_row(row, case_map[row["case_id"]])
    if set(case_rows) != set(case_map):
        raise CalibrationInputError(
            f"Reviewer form {form_number} must cover every development case."
        )
    for case_id, entries in case_rows.items():
        kinds = [entry["finding_type"] for entry in entries]
        if (
            ("no_error" in kinds and "error" in kinds)
            or ("abstain" in kinds and ("error" in kinds or "no_error" in kinds))
            or not ({"error", "no_error", "abstain"} & set(kinds))
        ):
            raise CalibrationInputError(
                f"Reviewer form {form_number} has conflicting or missing "
                f"case disposition for {case_id}."
            )
        scores = {
            tuple(
                int(entry[field])
                for field in (
                    "adequacy_1_to_5",
                    "fluency_1_to_5",
                    "voice_1_to_5",
                )
            )
            for entry in entries
            if entry["adequacy_1_to_5"]
        }
        if len(scores) > 1:
            raise CalibrationInputError(
                f"Reviewer form {form_number} has conflicting case scores."
            )
    return rows, next(iter(reviewer_ids)), case_rows


def _validate_review_row(row, case):
    finding_type = row["finding_type"]
    anchors_present = bool(row["source_anchor"] and row["candidate_anchor"])
    has_partial_anchor = bool(row["source_anchor"]) != bool(row["candidate_anchor"])
    if has_partial_anchor:
        raise CalibrationInputError(
            f"Reviewer form row {row['_row_number']} has incomplete anchors."
        )
    score_fields = (
        "adequacy_1_to_5",
        "fluency_1_to_5",
        "voice_1_to_5",
    )
    scores = [row[field] for field in score_fields]
    if any(scores) and not all(scores):
        raise CalibrationInputError(
            f"Reviewer form row {row['_row_number']} has incomplete dimension scores."
        )
    for field, score in zip(score_fields, scores):
        if score and (not score.isascii() or not score.isdecimal() or int(score) not in range(1, 6)):
            raise CalibrationInputError(
                f"Reviewer form row {row['_row_number']} has invalid {field}."
            )
    if finding_type == "error":
        if (
            not row["category"]
            or row["severity"].casefold() not in _SEVERITIES
            or not anchors_present
            or not row["rationale"]
            or not row["confidence"]
            or _normalize(row["source_anchor"]) not in _normalize(case["source_ja"])
            or _normalize(row["candidate_anchor"])
            not in _normalize(case["candidate_zh"])
        ):
            raise CalibrationInputError(
                f"Reviewer form row {row['_row_number']} has an invalid error finding."
            )
    elif finding_type == "no_error":
        if (
            row["category"]
            or row["severity"]
            or anchors_present
        ):
            raise CalibrationInputError(
                f"Reviewer form row {row['_row_number']} has fields on no_error."
            )
    elif finding_type == "abstain":
        if row["category"] or row["severity"]:
            raise CalibrationInputError(
                f"Reviewer form row {row['_row_number']} has fields on abstain."
            )
    elif finding_type in {"preference", "question"} and anchors_present:
        if (
            _normalize(row["source_anchor"]) not in _normalize(case["source_ja"])
            or _normalize(row["candidate_anchor"])
            not in _normalize(case["candidate_zh"])
        ):
            raise CalibrationInputError(
                f"Reviewer form row {row['_row_number']} has invalid anchors."
            )


def _match_error_row(row, items, controls):
    item_matches = [
        index
        for index, item in enumerate(items)
        if row["case_id"] == item["case_id"]
        and _anchor_contains(row["source_anchor"], item["source_anchor"])
        and _anchor_contains(row["candidate_anchor"], item["candidate_anchor"])
    ]
    control_matches = [
        index
        for index, item in enumerate(controls)
        if row["case_id"] == item["case_id"]
        and _anchor_contains(row["source_anchor"], item["source_anchor"])
        and _anchor_contains(row["candidate_anchor"], item["candidate_anchor"])
    ]
    matches = [("item", index) for index in item_matches] + [
        ("control", index) for index in control_matches
    ]
    if len(matches) == 1:
        return matches[0]
    return ("ambiguous", None) if matches else ("unmatched", None)


def _ratio(numerator, denominator):
    return round(numerator / denominator, 6) if denominator else None


def analyze_development_review_forms(
    review_form_bytes,
    *,
    packet=None,
    answer_key=None,
    packet_bytes=None,
    answer_key_bytes=None,
):
    """Return content-free descriptive agreement metrics for development forms."""
    if packet is None or answer_key is None:
        loaded_packet, loaded_key, loaded_packet_bytes, loaded_key_bytes = (
            load_development_calibration_materials()
        )
        packet = loaded_packet if packet is None else packet
        answer_key = loaded_key if answer_key is None else answer_key
        packet_bytes = loaded_packet_bytes if packet_bytes is None else packet_bytes
        answer_key_bytes = loaded_key_bytes if answer_key_bytes is None else answer_key_bytes
    _validate_development_materials(packet, answer_key)
    forms = list(review_form_bytes)
    if len(forms) < 2 or len(forms) > 10:
        raise CalibrationInputError("Provide between two and ten reviewer forms.")

    case_map = {case["case_id"]: case for case in packet["cases"]}
    parsed = []
    form_hashes = set()
    reviewer_ids = set()
    for index, raw in enumerate(forms, start=1):
        if not isinstance(raw, bytes):
            raise CalibrationInputError(
                f"Reviewer form {index} must be UTF-8 CSV bytes."
            )
        form_hash = hashlib.sha256(raw).hexdigest()
        if form_hash in form_hashes:
            raise CalibrationInputError("Reviewer forms must be distinct.")
        form_hashes.add(form_hash)
        rows, reviewer_id, case_rows = _parse_form(raw, case_map, index)
        if reviewer_id in reviewer_ids:
            raise CalibrationInputError("Reviewer IDs must be distinct.")
        reviewer_ids.add(reviewer_id)
        parsed.append(
            {
                "rows": rows,
                "case_rows": case_rows,
                "reviewer_id": reviewer_id,
                "input_sha256": form_hash,
            }
        )

    items = answer_key["items"]
    controls = answer_key["controls"]
    reviewer_summaries = []
    for reviewer_number, reviewer in enumerate(
        sorted(parsed, key=lambda item: item["input_sha256"]),
        start=1,
    ):
        detected_items = set()
        detected_severities = {}
        detected_categories = {}
        false_positive_controls = set()
        matched_anchors = set()
        ambiguous_errors = 0
        unmatched_errors = 0
        other_findings = 0
        for row in reviewer["rows"]:
            if row["finding_type"] != "error":
                other_findings += int(
                    row["finding_type"] in {"preference", "question"}
                )
                continue
            match_kind, match_index = _match_error_row(row, items, controls)
            if match_kind == "item":
                match = (match_kind, match_index)
                if match in matched_anchors:
                    raise CalibrationInputError(
                        "A reviewer reported the same keyed anchor more than once."
                    )
                matched_anchors.add(match)
                detected_items.add(match_index)
                detected_severities[match_index] = (
                    row["severity"].casefold() == items[match_index]["severity"]
                )
                detected_categories[match_index] = (
                    _normalize(row["category"])
                    == _normalize(items[match_index]["category"])
                )
            elif match_kind == "control":
                match = (match_kind, match_index)
                if match in matched_anchors:
                    raise CalibrationInputError(
                        "A reviewer reported the same keyed anchor more than once."
                    )
                matched_anchors.add(match)
                false_positive_controls.add(match_index)
            elif match_kind == "ambiguous":
                ambiguous_errors += 1
            else:
                unmatched_errors += 1

        abstained_cases = {
            case_id
            for case_id, rows in reviewer["case_rows"].items()
            if any(row["finding_type"] == "abstain" for row in rows)
        }
        score_rows = {}
        for case_id, rows in reviewer["case_rows"].items():
            for row in rows:
                if row["adequacy_1_to_5"]:
                    score_rows[case_id] = tuple(
                        int(row[field])
                        for field in (
                            "adequacy_1_to_5",
                            "fluency_1_to_5",
                            "voice_1_to_5",
                        )
                    )
                    break
        dimension_means = {}
        for dimension_index, name in enumerate(
            ("adequacy", "fluency", "voice")
        ):
            values = [score[dimension_index] for score in score_rows.values()]
            dimension_means[name] = (
                round(sum(values) / len(values), 4) if values else None
            )
        reviewer_summaries.append(
            {
                "reviewer": f"reviewer-{reviewer_number:02d}",
                "input_sha256": reviewer["input_sha256"],
                "case_count": len(case_map),
                "abstained_case_count": len(abstained_cases),
                "scored_case_count": len(score_rows),
                "dimension_score_means": dimension_means,
                "seeded_item_count": len(items),
                "seeded_items_evaluable": sum(
                    1
                    for item in items
                    if item["case_id"] not in abstained_cases
                ),
                "seeded_items_detected": len(detected_items),
                "seeded_detection_rate": _ratio(
                    len(detected_items),
                    sum(
                        1
                        for item in items
                        if item["case_id"] not in abstained_cases
                    ),
                ),
                "severe_item_count": sum(
                    item["severity"] == "severe" for item in items
                ),
                "severe_items_evaluable": sum(
                    1
                    for item in items
                    if item["severity"] == "severe"
                    and item["case_id"] not in abstained_cases
                ),
                "severe_items_detected": sum(
                    1
                    for index in detected_items
                    if items[index]["severity"] == "severe"
                ),
                "correct_severity_count": sum(detected_severities.values()),
                "correct_category_count": sum(detected_categories.values()),
                "control_count": len(controls),
                "control_false_positive_count": len(false_positive_controls),
                "unmatched_error_count": unmatched_errors,
                "ambiguous_error_count": ambiguous_errors,
                "other_finding_count": other_findings,
                "_detected_items": detected_items,
                "_abstained_cases": abstained_cases,
                "_false_positive_controls": false_positive_controls,
            }
        )

    scored_item_indices = [
        index
        for index, item in enumerate(items)
        if all(
            item["case_id"] not in summary["_abstained_cases"]
            for summary in reviewer_summaries
        )
    ]
    unanimous_item_count = sum(
        len(
            {
                index in summary["_detected_items"]
                for summary in reviewer_summaries
            }
        )
        == 1
        for index in scored_item_indices
    )
    scored_control_indices = [
        index
        for index, control in enumerate(controls)
        if all(
            control["case_id"] not in summary["_abstained_cases"]
            for summary in reviewer_summaries
        )
    ]
    unanimous_control_count = sum(
        len(
            {
                index in summary["_false_positive_controls"]
                for summary in reviewer_summaries
            }
        )
        == 1
        for index in scored_control_indices
    )

    public_summaries = [
        {
            key: value
            for key, value in summary.items()
            if not key.startswith("_")
        }
        for summary in reviewer_summaries
    ]
    return {
        "schema": REPORT_SCHEMA,
        "split": "development",
        "packet_id": packet["packet_id"],
        "answer_key_id": answer_key["key_id"],
        "method": "normalized_anchor_pair_containment",
        "reviewer_count": len(reviewer_summaries),
        "case_count": len(case_map),
        "seeded_item_count": len(items),
        "severe_item_count": sum(
            item["severity"] == "severe" for item in items
        ),
        "control_count": len(controls),
        "reviewers": public_summaries,
        "inter_reviewer": {
            "seeded_items_evaluable": len(scored_item_indices),
            "seeded_detection_agreement_count": unanimous_item_count,
            "seeded_detection_agreement_rate": _ratio(
                unanimous_item_count,
                len(scored_item_indices),
            ),
            "controls_evaluable": len(scored_control_indices),
            "control_decision_agreement_count": unanimous_control_count,
            "control_decision_agreement_rate": _ratio(
                unanimous_control_count,
                len(scored_control_indices),
            ),
        },
        "input_sha256": {
            "development_packet": hashlib.sha256(
                packet_bytes
                if packet_bytes is not None
                else json.dumps(
                    packet,
                    ensure_ascii=False,
                    separators=(",", ":"),
                    sort_keys=True,
                ).encode("utf-8")
            ).hexdigest(),
            "development_answer_key": hashlib.sha256(
                answer_key_bytes
                if answer_key_bytes is not None
                else json.dumps(
                    answer_key,
                    ensure_ascii=False,
                    separators=(",", ":"),
                    sort_keys=True,
                ).encode("utf-8")
            ).hexdigest(),
        },
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "limitations": [
            "Synthetic reviewer calibration only; not Gemini model quality or translation-quality evidence.",
            "Anchor matching is conservative; unmatched and ambiguous findings require human adjudication.",
            "Control false positives cover only the explicitly keyed control anchors.",
            "Agreement summaries are descriptive and do not establish reviewer validity.",
        ],
    }
