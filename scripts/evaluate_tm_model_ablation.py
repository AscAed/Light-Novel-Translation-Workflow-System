"""Join and evaluate paired Embedding x Gemini Decision gold datasets."""

import json
import os
import sys
import hashlib
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tm_embedding_evaluation import reject_duplicate_json_keys
from tm_evaluation_statistics import (
    DEFAULT_BOOTSTRAP_RESAMPLES,
    DEFAULT_BOOTSTRAP_SEED,
)
from tm_model_ablation_evaluation import (
    consume_model_ablation_held_out,
    evaluate_model_ablation,
    freeze_model_ablation_development,
)


_MAX_DATASET_BYTES = 10 * 1024 * 1024


def _is_reparse_point(path):
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (callable(is_junction) and is_junction())


def _read_json(path, label):
    dataset_path = Path(path)
    if _is_reparse_point(dataset_path) or not dataset_path.is_file():
        raise ValueError(f"{label} must be a regular, non-linked file")
    dataset_path = dataset_path.resolve(strict=True)
    repository = Path(__file__).resolve().parent.parent
    try:
        common = os.path.commonpath(
            (
                os.path.normcase(str(repository)),
                os.path.normcase(str(dataset_path)),
            )
        )
    except ValueError:
        common = ""
    if common == os.path.normcase(str(repository)):
        raise ValueError(f"{label} must be outside the repository")
    if dataset_path.stat().st_size > _MAX_DATASET_BYTES:
        raise ValueError(f"{label} exceeds the 10 MiB limit")
    payload = dataset_path.read_bytes()
    if len(payload) > _MAX_DATASET_BYTES:
        raise ValueError(f"{label} exceeds the 10 MiB limit")
    return (
        json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=reject_duplicate_json_keys,
        ),
        hashlib.sha256(payload).hexdigest(),
    )


def _require_split_only_inputs(datasets, query_groups, split):
    if any(
        not isinstance(dataset, dict)
        or not isinstance(dataset.get("records"), list)
        or not dataset["records"]
        or any(
            not isinstance(record, dict) or record.get("split") != split
            for record in dataset["records"]
        )
        for dataset in datasets
    ):
        raise ValueError(f"Each evaluation file must contain only {split} records.")
    if query_groups is not None:
        if not isinstance(query_groups, dict) or (
            not isinstance(query_groups.get("records"), list)
            or not query_groups["records"]
            or any(
                not isinstance(record, dict) or record.get("split") != split
                for record in query_groups["records"]
            )
        ):
            raise ValueError(f"Query groups must contain only {split} records.")


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(
        description=(
            "Evaluate paired cosine, Noul, Choice, and Score rankings for "
            "baseline and candidate TM embedding indexes."
        )
    )
    parser.add_argument("embedding_dataset_json")
    parser.add_argument("baseline_decision_dataset_json")
    parser.add_argument("candidate_decision_dataset_json")
    parser.add_argument(
        "--split",
        choices=("development", "held_out"),
        default="development",
    )
    parser.add_argument(
        "--freeze-development",
        action="store_true",
        help="Review and freeze a development-only report before held-out access.",
    )
    parser.add_argument(
        "--state-directory",
        help="Existing private directory for freeze and one-time held-out artifacts.",
    )
    parser.add_argument(
        "--query-groups",
        help="Optional local content-free query-to-chapter mapping.",
    )
    parser.add_argument(
        "--bootstrap-resamples",
        type=int,
        default=DEFAULT_BOOTSTRAP_RESAMPLES,
    )
    parser.add_argument(
        "--bootstrap-seed",
        type=int,
        default=DEFAULT_BOOTSTRAP_SEED,
    )
    args = parser.parse_args(argv)
    if args.query_groups is None and (
        args.bootstrap_resamples != DEFAULT_BOOTSTRAP_RESAMPLES
        or args.bootstrap_seed != DEFAULT_BOOTSTRAP_SEED
    ):
        parser.error("--bootstrap-* options require --query-groups.")
    if args.freeze_development and args.split != "development":
        parser.error("--freeze-development requires --split development.")
    if (args.freeze_development or args.split == "held_out") and not args.state_directory:
        parser.error("Freeze and held-out operations require --state-directory.")

    try:
        embedding_dataset, embedding_sha256 = _read_json(
            args.embedding_dataset_json,
            "Embedding dataset",
        )
        baseline_decision_dataset, baseline_sha256 = _read_json(
            args.baseline_decision_dataset_json,
            "Baseline Decision dataset",
        )
        candidate_decision_dataset, candidate_sha256 = _read_json(
            args.candidate_decision_dataset_json,
            "Candidate Decision dataset",
        )
        query_groups = None
        query_groups_sha256 = None
        if args.query_groups:
            query_groups, query_groups_sha256 = _read_json(
                args.query_groups,
                "Query-group data",
            )
        _require_split_only_inputs(
            (
                embedding_dataset,
                baseline_decision_dataset,
                candidate_decision_dataset,
            ),
            query_groups,
            args.split,
        )
        input_sha256 = {
            "embedding": embedding_sha256,
            "baseline_decision": baseline_sha256,
            "candidate_decision": candidate_sha256,
            "query_groups": query_groups_sha256,
        }
        report = evaluate_model_ablation(
            embedding_dataset,
            baseline_decision_dataset,
            candidate_decision_dataset,
            split=args.split,
            query_groups=query_groups,
            bootstrap_resamples=args.bootstrap_resamples,
            bootstrap_seed=args.bootstrap_seed,
        )
        if args.freeze_development:
            print(json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True))
            if input("Review this development report, then type FREEZE DEVELOPMENT > ").strip() != "FREEZE DEVELOPMENT":
                print("Development freeze cancelled; no freeze was written.", file=sys.stderr)
                return 130
            marker_path = freeze_model_ablation_development(
                (
                    embedding_dataset,
                    baseline_decision_dataset,
                    candidate_decision_dataset,
                ),
                report,
                input_sha256,
                args.state_directory,
                query_groups=query_groups,
                bootstrap_resamples=args.bootstrap_resamples,
                bootstrap_seed=args.bootstrap_seed,
            )
            print(
                f"Development freeze recorded as {marker_path.name}.",
                file=sys.stderr,
            )
            return 0
        if args.split == "held_out":
            if input("Type RUN HELD_OUT ONCE to evaluate the frozen holdout > ").strip() != "RUN HELD_OUT ONCE":
                print("Held-out evaluation cancelled; no result was written.", file=sys.stderr)
                return 130
            result_path = consume_model_ablation_held_out(
                (
                    embedding_dataset,
                    baseline_decision_dataset,
                    candidate_decision_dataset,
                ),
                report,
                input_sha256,
                args.state_directory,
                query_groups=query_groups,
                bootstrap_resamples=args.bootstrap_resamples,
                bootstrap_seed=args.bootstrap_seed,
            )
            print(json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True))
            print(
                f"One-time held-out result recorded as {result_path.name}.",
                file=sys.stderr,
            )
            return 0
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
