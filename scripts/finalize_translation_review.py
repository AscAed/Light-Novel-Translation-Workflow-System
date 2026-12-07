"""Create an immutable approval receipt from a fully passed review checklist."""

import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from translation_review import finalize_translation_review  # noqa: E402


def _reject_duplicate_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Review JSON contains a duplicate field.")
        result[key] = value
    return result


def _reject_non_finite_json_constant(_value):
    raise ValueError("Review JSON contains a non-finite numeric value.")


def _parse_json_object(value: str) -> dict:
    try:
        parsed = json.loads(
            value,
            object_pairs_hook=_reject_duplicate_json_keys,
            parse_constant=_reject_non_finite_json_constant,
            parse_float=lambda number: _parse_finite_float(number),
        )
    except json.JSONDecodeError as exc:
        raise ValueError("Review checks must be valid JSON.") from exc
    if not isinstance(parsed, dict):
        raise ValueError("Review checks must be a JSON object.")
    return parsed


def _parse_finite_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("Review JSON contains a non-finite numeric value.")
    return parsed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Create a create-only review approval receipt after every "
            "publication check passes."
        )
    )
    parser.add_argument("--run-directory", required=True)
    parser.add_argument("--episode-id", required=True)
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--reviewed-at-utc", required=True)
    parser.add_argument("--independence-confirmed", action="store_true")
    parser.add_argument("--checks", required=True)
    args = parser.parse_args(argv)

    try:
        checks = _parse_json_object(args.checks)
        report = finalize_translation_review(
            args.run_directory,
            args.episode_id,
            reviewer_id=args.reviewer,
            reviewed_at_utc=args.reviewed_at_utc,
            independence_confirmed=args.independence_confirmed,
            checks=checks,
        )
    except (OSError, UnicodeError, ValueError, FileExistsError, KeyError) as exc:
        print(
            f"ERROR: review approval refused ({type(exc).__name__}).",
            file=sys.stderr,
        )
        return 1

    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
