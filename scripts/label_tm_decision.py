"""Review a private Decision label sheet locally without calling a provider."""

import argparse
import json
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tm_decision_labeling import (
    LabelSheetError,
    LabelingCancelled,
    NeedsAdjudication,
    load_label_sheet,
    review_label_sheet_with_scores,
    serialize_human_score_labels,
    serialize_labeled_trial,
)
from tm_decision_trial import (
    TrialInputError,
    TrialStateError,
    validate_trial_paths,
)
from utils import resolve_child_path, write_new_child_bytes_atomically


def _validate_paths(worksheet_path, output_path, human_score_output=None):
    worksheet = Path(worksheet_path)
    target = Path(output_path)
    if not target.is_absolute() or target.name in {"", ".", ".."}:
        raise LabelSheetError("Output path must be an absolute file path.")
    score_target = (
        Path(human_score_output)
        if human_score_output is not None
        else target.with_name(f"{target.stem}.human-scores.json")
    )
    if (
        not score_target.is_absolute()
        or score_target.name in {"", ".", ".."}
        or score_target == target
    ):
        raise LabelSheetError(
            "Human score output must be a distinct absolute file path."
        )
    try:
        worksheet, output_directory = validate_trial_paths(
            worksheet,
            target.parent,
        )
        _, score_output_directory = validate_trial_paths(
            worksheet,
            score_target.parent,
        )
        target = resolve_child_path(
            str(output_directory),
            target.name,
            allow_missing=True,
        )
        score_target = resolve_child_path(
            str(score_output_directory),
            score_target.name,
            allow_missing=True,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        raise LabelSheetError("Worksheet or output path is outside the private boundary.") from exc
    if (
        target == score_target
        or target.exists()
        or target.is_symlink()
        or score_target.exists()
        or score_target.is_symlink()
    ):
        raise LabelSheetError("Output already exists; refusing to overwrite.")
    return worksheet, output_directory, target, score_output_directory, score_target


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Label a private Gemini Decision worksheet locally; no profile, "
            "credentials, network, or provider is used."
        )
    )
    parser.add_argument("worksheet_json", help="Private label worksheet JSON.")
    parser.add_argument(
        "output_json",
        help="New absolute path outside the repository for the labeled trial input.",
    )
    parser.add_argument(
        "--human-score-output",
        help=(
            "Optional new absolute path for the 0-4 human score sidecar; "
            "defaults beside output_json."
        ),
    )
    parser.add_argument("--reviewer", required=True, help="Opaque reviewer label.")
    args = parser.parse_args(argv)

    try:
        (
            worksheet_path,
            output_directory,
            target,
            score_output_directory,
            score_target,
        ) = _validate_paths(
            args.worksheet_json,
            args.output_json,
            args.human_score_output,
        )
        worksheet, worksheet_sha256 = load_label_sheet(worksheet_path)
        print(
            json.dumps(
                {
                    "action": "labeling_started",
                    "dataset_id": worksheet["experiment"]["dataset_id"],
                    "split": worksheet["split"],
                    "query_count": len(worksheet["records"]),
                    "candidate_count": sum(
                        len(record["candidate_ids"])
                        for record in worksheet["records"]
                    ),
                },
                ensure_ascii=True,
                sort_keys=True,
            )
        )
        print(
            "Candidate order is randomized for display. The prompt does not "
            "show IDs, cosine rank, or Decision output. Enter u if evidence is "
            "insufficient; the dataset will not be finalized."
        )
        labeled, human_score_labels = review_label_sheet_with_scores(
            worksheet,
            worksheet_sha256,
            args.reviewer,
            input_fn=input,
            output=sys.stdout,
            shuffle=secrets.SystemRandom().shuffle,
        )
        write_new_child_bytes_atomically(
            str(score_output_directory),
            score_target.name,
            serialize_human_score_labels(human_score_labels),
        )
        write_new_child_bytes_atomically(
            str(output_directory),
            target.name,
            serialize_labeled_trial(labeled),
        )
        print(
            json.dumps(
                {
                    "action": "labeled_trial_created",
                    "dataset_id": worksheet["experiment"]["dataset_id"],
                    "split": worksheet["split"],
                    "query_count": len(worksheet["records"]),
                    "reviewer_label": args.reviewer,
                    "reviewer_identity_authenticated": False,
                    "output": str(target),
                    "human_score_output": str(score_target),
                    "provider_requests": 0,
                },
                ensure_ascii=True,
                sort_keys=True,
            )
        )
        return 0
    except (LabelSheetError, TrialInputError) as exc:
        print(f"Decision label worksheet rejected: {exc}", file=sys.stderr)
        return 2
    except NeedsAdjudication as exc:
        print(f"Decision labeling paused: {exc}", file=sys.stderr)
        return 3
    except LabelingCancelled:
        print("Decision labeling cancelled; no labeled dataset was created.")
        return 130
    except KeyboardInterrupt:
        print("Decision labeling interrupted; no labeled dataset was created.")
        return 130
    except (OSError, PermissionError, TrialStateError, ValueError) as exc:
        print(
            f"Decision labeling stopped ({type(exc).__name__}); "
            "no provider request was sent.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
