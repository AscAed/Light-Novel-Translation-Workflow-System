"""Aggregate offline retrieval metrics for baseline and candidate TM indexes."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tm_embedding_evaluation import (
    evaluate_dataset,
    reject_duplicate_json_keys,
)
from tm_evaluation_statistics import (
    DEFAULT_BOOTSTRAP_RESAMPLES,
    DEFAULT_BOOTSTRAP_SEED,
)


_MAX_DATASET_BYTES = 10 * 1024 * 1024


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(
        description=(
            "Compare local baseline and candidate TM rankings from a "
            "content-free dataset of IDs, labels, and optional latency values."
        )
    )
    parser.add_argument("dataset_json", help="Path to the local evaluation JSON.")
    parser.add_argument(
        "--split",
        choices=("development", "held_out"),
        default="development",
        help=(
            "Split to report. held_out should be used only after the "
            "candidate and acceptance criteria are frozen."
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
        report = evaluate_dataset(
            dataset,
            split=args.split,
            query_groups=query_groups,
            bootstrap_resamples=args.bootstrap_resamples,
            bootstrap_seed=args.bootstrap_seed,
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
