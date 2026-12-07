"""Preview or explicitly send one advisory Gemini Decision translation audit."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from translation_decision_shadow import (  # noqa: E402
    run_translation_decision_shadow,
)


def main(argv=None, *, input_fn=input):
    parser = argparse.ArgumentParser(
        description=(
            "Capture hash-bound, advisory-only Gemini Decision 1 risk signals "
            "for one current translation candidate."
        )
    )
    parser.add_argument("--run-directory", required=True)
    parser.add_argument("--episode-id", required=True)
    parser.add_argument("--review-policy-file", required=True)
    parser.add_argument("--candidate-file")
    parser.add_argument(
        "--send",
        action="store_true",
        help="After preview and an exact SEND confirmation, call Gemini Decision 1.",
    )
    parser.add_argument(
        "--resolve-unknown-not-sent",
        action="store_true",
        help=(
            "Resolve the latest sent_unknown request only after an exact "
            "provider-log confirmation that Google did not receive it."
        ),
    )
    args = parser.parse_args(argv)
    if args.resolve_unknown_not_sent and not args.send:
        parser.error("--resolve-unknown-not-sent requires --send.")

    try:
        result = asyncio.run(
            run_translation_decision_shadow(
                args.run_directory,
                args.episode_id,
                args.review_policy_file,
                candidate_file=args.candidate_file,
                send=args.send,
                resolve_unknown_not_sent=args.resolve_unknown_not_sent,
                input_fn=input_fn,
            )
        )
    except (OSError, UnicodeError, ValueError, RuntimeError, KeyError) as exc:
        print(
            f"ERROR: Gemini Decision shadow refused ({type(exc).__name__}).",
            file=sys.stderr,
        )
        return 1

    print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    if result["action"] == "cancelled":
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
