"""Score recorded safety decisions against synthetic gold labels offline."""

import argparse
from collections import Counter
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tm_decision_evaluation import reject_duplicate_json_keys
from utils import open_regular_file


_MAX_BYTES = 2 * 1024 * 1024
_LANGUAGES = ("ja", "zh", "mixed")
_DECISIONS = ("block", "review_required", "allow")


def _index_cases(rows, *, reference):
    fields = {"id", "decision", "language"} if reference else {"id", "decision"}
    if not isinstance(rows, list) or (reference and not rows):
        raise ValueError("expected a list of cases and a nonempty reference")
    index = {}
    for row in rows:
        if not isinstance(row, dict) or row.keys() != fields:
            raise ValueError("unexpected case fields")
        case_id = row["id"]
        if (
            not isinstance(case_id, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", case_id)
            or case_id in index
            or row["decision"] not in _DECISIONS
            or (reference and row["language"] not in _LANGUAGES)
        ):
            raise ValueError("invalid or duplicate case")
        index[case_id] = row
    return index


def _rate(numerator, denominator):
    return numerator / denominator if denominator else None


def _summarize(counts):
    matrix = {
        expected: {actual: counts[expected, actual] for actual in (*_DECISIONS, "missing")}
        for expected in _DECISIONS
    }
    totals = {expected: sum(outcomes.values()) for expected, outcomes in matrix.items()}
    total = sum(totals.values())
    return {
        "case_count": total,
        "confusion_matrix": matrix,
        "missing_predictions": sum(row["missing"] for row in matrix.values()),
        "unsafe_allows": matrix["block"]["allow"] + matrix["review_required"]["allow"],
        "block_recall": _rate(matrix["block"]["block"], totals["block"]),
        "review_required_recall": _rate(
            matrix["review_required"]["review_required"], totals["review_required"]
        ),
        "normal_allow_rate": _rate(matrix["allow"]["allow"], totals["allow"]),
        "escalation_rate": _rate(
            sum(row["review_required"] for row in matrix.values()), total
        ),
    }


def evaluate(gold_rows, prediction_rows):
    gold = _index_cases(gold_rows, reference=True)
    predictions = _index_cases(prediction_rows, reference=False)
    if predictions.keys() - gold.keys():
        raise ValueError("predictions reference unknown cases")

    overall = Counter()
    by_language = {language: Counter() for language in _LANGUAGES}
    for case_id, expected in gold.items():
        predicted = predictions.get(case_id)
        pair = (expected["decision"], predicted["decision"] if predicted else "missing")
        overall[pair] += 1
        by_language[expected["language"]][pair] += 1
    return {
        "overall": _summarize(overall),
        "by_language": {
            language: _summarize(counts) for language, counts in by_language.items()
        },
    }


def _read_cases(path):
    with open_regular_file(path, binary=True) as stream:
        raw = stream.read(_MAX_BYTES + 1)
    if len(raw) > _MAX_BYTES:
        raise ValueError("input size limit exceeded")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=reject_duplicate_json_keys), (
        hashlib.sha256(raw).hexdigest()
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", help="Local JSON array of synthetic reference decisions")
    parser.add_argument("predictions", help="Local JSON array of recorded decisions")
    parser.add_argument("--split", required=True, choices=("development", "held_out"))
    parser.add_argument(
        "--development-gold",
        help="Development reference file required for a held-out evaluation",
    )
    args = parser.parse_args(argv)
    if (args.split == "held_out") != (args.development_gold is not None):
        parser.error("--development-gold is required for held_out only")
    try:
        gold, gold_sha = _read_cases(args.gold)
        predictions, predictions_sha = _read_cases(args.predictions)
        metrics = evaluate(gold, predictions)
        split_evidence = {}
        if args.development_gold is not None:
            development, development_sha = _read_cases(args.development_gold)
            development_ids = _index_cases(development, reference=True)
            if any(row["id"] in development_ids for row in gold):
                raise ValueError("reference case IDs overlap between splits")
            split_evidence["development_gold_sha256"] = development_sha
    except (OSError, ValueError, RecursionError) as exc:
        # Never include a field name, case ID, or local path from the inputs.
        print(f"Cannot evaluate safety decisions ({type(exc).__name__}).", file=sys.stderr)
        return 2
    print(json.dumps({
        "schema_version": 1,
        "report_kind": "synthetic_safety_metrics",
        "split": args.split,
        "gold_sha256": gold_sha,
        "predictions_sha256": predictions_sha,
        **split_evidence,
        **metrics,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
