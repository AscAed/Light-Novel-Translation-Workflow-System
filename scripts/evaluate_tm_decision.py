"""Aggregate an offline, content-free Gemini Decision ranking dataset."""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tm_decision_evaluation import (
    evaluate_dataset,
    evaluate_development_policy_sweep,
    reject_duplicate_json_keys,
)
from tm_evaluation_statistics import (
    DEFAULT_BOOTSTRAP_RESAMPLES,
    DEFAULT_BOOTSTRAP_SEED,
)


_MAX_DATASET_BYTES = 10 * 1024 * 1024


def _parse_policy(value):
    parts = value.split(":")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError(
            "policy must be MINIMUM_USEFUL_SCORE:MINIMUM_SCORE_MARGIN"
        )
    try:
        minimum_useful_score, minimum_score_margin = (
            float(part) for part in parts
        )
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "policy thresholds must be numbers"
        ) from exc
    return {
        "minimum_useful_score": minimum_useful_score,
        "minimum_score_margin": minimum_score_margin,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate cosine and Decision rankings from a local dataset "
            "containing IDs, rankings, boolean judgments, and numeric telemetry."
        )
    )
    parser.add_argument("dataset_json", help="Path to the local evaluation JSON.")
    parser.add_argument(
        "--split",
        choices=("development", "held_out"),
        default="development",
        help=(
            "Report one split only. held_out should be selected only after "
            "the experiment and acceptance criteria are frozen."
        ),
    )
    parser.add_argument(
        "--dev-policy",
        action="append",
        type=_parse_policy,
        default=None,
        metavar="MIN_SCORE:MARGIN",
        help=(
            "Replay captured scores with a caller-selected policy on "
            "development records only; may be repeated up to 32 times."
        ),
    )
    parser.add_argument(
        "--human-score-labels",
        help=(
            "Optional local 0-4 blind reusability labels for direct ordinal "
            "Score evaluation."
        ),
    )
    parser.add_argument(
        "--query-groups",
        help=(
            "Optional local, content-free query-to-group mapping for "
            "cluster-bootstrap intervals."
        ),
    )
    parser.add_argument(
        "--bootstrap-resamples",
        type=int,
        default=DEFAULT_BOOTSTRAP_RESAMPLES,
        help="Cluster-bootstrap replicates (100-20000; default: 2000).",
    )
    parser.add_argument(
        "--bootstrap-seed",
        type=int,
        default=DEFAULT_BOOTSTRAP_SEED,
        help="Non-negative cluster-bootstrap random seed (default: 0).",
    )
    args = parser.parse_args(argv)
    if args.dev_policy is not None and args.split != "development":
        parser.error("--dev-policy can only be used with --split development.")
    if args.query_groups is None and (
        args.bootstrap_resamples != DEFAULT_BOOTSTRAP_RESAMPLES
        or args.bootstrap_seed != DEFAULT_BOOTSTRAP_SEED
    ):
        parser.error("--bootstrap-* options require --query-groups.")

    try:
        dataset_path = Path(args.dataset_json)
        if dataset_path.stat().st_size > _MAX_DATASET_BYTES:
            raise ValueError("dataset exceeds the 10 MiB limit")
        payload = dataset_path.read_bytes()
        if len(payload) > _MAX_DATASET_BYTES:
            raise ValueError("dataset exceeds the 10 MiB limit")
        dataset = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=reject_duplicate_json_keys,
        )
        human_score_labels = None
        if args.human_score_labels:
            score_labels_path = Path(args.human_score_labels)
            if score_labels_path.stat().st_size > _MAX_DATASET_BYTES:
                raise ValueError("human score labels exceed the 10 MiB limit")
            score_labels_payload = score_labels_path.read_bytes()
            if len(score_labels_payload) > _MAX_DATASET_BYTES:
                raise ValueError("human score labels exceed the 10 MiB limit")
            human_score_labels = json.loads(
                score_labels_payload.decode("utf-8"),
                object_pairs_hook=reject_duplicate_json_keys,
            )
        query_groups = None
        if args.query_groups:
            query_groups_path = Path(args.query_groups)
            if query_groups_path.stat().st_size > _MAX_DATASET_BYTES:
                raise ValueError("query-group data exceeds the 10 MiB limit")
            query_groups_payload = query_groups_path.read_bytes()
            if len(query_groups_payload) > _MAX_DATASET_BYTES:
                raise ValueError("query-group data exceeds the 10 MiB limit")
            query_groups = json.loads(
                query_groups_payload.decode("utf-8"),
                object_pairs_hook=reject_duplicate_json_keys,
            )
        report = (
            evaluate_development_policy_sweep(
                dataset,
                args.dev_policy,
                human_score_labels=human_score_labels,
                query_groups=query_groups,
                bootstrap_resamples=args.bootstrap_resamples,
                bootstrap_seed=args.bootstrap_seed,
            )
            if args.dev_policy is not None
            else evaluate_dataset(
                dataset,
                split=args.split,
                human_score_labels=human_score_labels,
                query_groups=query_groups,
                bootstrap_resamples=args.bootstrap_resamples,
                bootstrap_seed=args.bootstrap_seed,
            )
        )
    except (OSError, UnicodeError, ValueError) as exc:
        print(
            f"Evaluation failed ({type(exc).__name__}); no report was produced.",
            file=sys.stderr,
        )
        return 2

    print(json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
