"""Score local API L2 reviewer outputs against the synthetic development key."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api_l2_evaluation import ApiL2EvaluationError, evaluate_files


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", help="Synthetic development packet JSON")
    parser.add_argument("answer_key", help="Synthetic development answer key JSON")
    parser.add_argument("results", help="Local reviewer result JSON")
    parser.add_argument("--split", required=True, choices=("development",))
    args = parser.parse_args(argv)
    try:
        report = evaluate_files(args.packet, args.answer_key, args.results)
    except (OSError, ApiL2EvaluationError, RecursionError) as exc:
        print(f"Cannot evaluate synthetic API L2 results ({type(exc).__name__}).",
              file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
