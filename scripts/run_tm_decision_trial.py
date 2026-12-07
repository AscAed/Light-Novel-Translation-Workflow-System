"""Capture an explicitly authorized, human-labeled Gemini Decision trial."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tm_decision_trial import (
    TrialInputError,
    TrialStateError,
    execute_trial,
    freeze_development,
    load_trial_input,
    resolve_unknown_request,
    summarize_trial,
    validate_trial_paths,
)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Capture content-free Decision metrics from a private, "
            "human-labeled local trial."
        )
    )
    parser.add_argument("trial_json", help="Private single-split trial input JSON.")
    parser.add_argument("output_directory", help="Existing private directory outside the repository.")
    parser.add_argument(
        "--split",
        choices=("development", "held_out"),
        default="development",
    )
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--send",
        action="store_true",
        help="Send the selected split to the saved Gemini Decision binding.",
    )
    action.add_argument(
        "--freeze-development",
        action="store_true",
        help="Freeze completed development results before a held-out run.",
    )
    action.add_argument(
        "--resolve-unknown",
        metavar="QUERY_ID",
        help="Resolve one sent_unknown request after checking provider-side status.",
    )
    parser.add_argument(
        "--resolution",
        choices=("confirmed_not_sent", "record_as_error"),
        help="Resolution for --resolve-unknown.",
    )
    args = parser.parse_args(argv)
    if args.resolution is not None and args.resolve_unknown is None:
        parser.error("--resolution requires --resolve-unknown.")
    if args.resolve_unknown is not None and args.resolution is None:
        parser.error("--resolve-unknown requires --resolution.")

    try:
        input_path, output_directory = validate_trial_paths(
            args.trial_json,
            args.output_directory,
        )
        trial, input_sha256 = load_trial_input(input_path, split=args.split)
        summary = summarize_trial(trial)
        if args.resolve_unknown is not None:
            if args.resolution == "confirmed_not_sent":
                confirmation = input(
                    "Only continue if provider-side records confirm no request "
                    "was received. Type CONFIRM NOT SENT > "
                ).strip()
                expected_confirmation = "CONFIRM NOT SENT"
            else:
                confirmation = input(
                    "This records the result as failed and permanently skips "
                    "automatic retry. Type RECORD ERROR > "
                ).strip()
                expected_confirmation = "RECORD ERROR"
            if confirmation != expected_confirmation:
                print("Resolution cancelled; trial state was not changed.")
                return 130
            resolution = resolve_unknown_request(
                trial,
                input_sha256,
                output_directory,
                args.resolve_unknown,
                args.resolution,
            )
            print(
                json.dumps(
                    {
                        "action": resolution,
                        "dataset_id": summary["dataset_id"],
                        "split": summary["split"],
                    },
                    ensure_ascii=True,
                    sort_keys=True,
                )
            )
            return 0
        if args.freeze_development:
            result_path = freeze_development(
                trial,
                input_sha256,
                output_directory,
            )
            print(
                json.dumps(
                    {
                        "action": "development_frozen",
                        "dataset_id": summary["dataset_id"],
                        "split": summary["split"],
                        "result_file": result_path.name,
                        "query_count": summary["query_count"],
                    },
                    ensure_ascii=True,
                    sort_keys=True,
                )
            )
            return 0

        print(json.dumps(summary, ensure_ascii=True, sort_keys=True))
        if not args.send:
            print("Dry run only; no profile or credentials were read.")
            return 0

        print(
            f"Up to {summary['query_count']} requests will send source and "
            "translation text to Gemini Decision 1. Each request includes "
            "the existing Noul checks and the experimental Choice and Score "
            "judgments; these do not add another request. Cost is not estimated. "
            "Existing checkpoints are skipped."
        )
        if input("Type SEND to continue > ").strip() != "SEND":
            print("Trial cancelled; no profile or credentials were read.")
            return 130
        result_path = execute_trial(
            trial,
            input_sha256,
            output_directory,
        )
        print(
            json.dumps(
                {
                    "action": "trial_captured",
                    "dataset_id": summary["dataset_id"],
                    "split": summary["split"],
                    "result_file": result_path.name,
                    "query_count": summary["query_count"],
                },
                ensure_ascii=True,
                sort_keys=True,
            )
        )
        return 0
    except TrialInputError as exc:
        print(f"Trial input rejected: {exc}", file=sys.stderr)
        return 2
    except TrialStateError as exc:
        print(f"Trial stopped safely: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print(
            "Trial interrupted. Any pending sent_unknown intent blocks automatic resend.",
            file=sys.stderr,
        )
        return 130
    except (OSError, ValueError, PermissionError) as exc:
        print(
            f"Trial stopped ({type(exc).__name__}); sensitive data was not included.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
